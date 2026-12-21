"""One way to find kbdd: on PATH, or under ~/.sodan/runtime where setup installs it with a Node of its own.

The MCP launcher and the plugin's kbdd client both use it, so a kbdd that is only under ~/.sodan still serves a session.
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import kbdd_command
import pytest
from kbdd_client import KbddClient, KbddUnavailable

PLUGIN = Path(__file__).resolve().parents[3] / "plugin"
FAKE = Path(__file__).resolve().parents[1] / "fixtures" / "fake_kbdd.py"
SYSTEM_PATH = "/usr/bin:/bin"


def executable(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


def sodan_node(home: Path) -> Path:
    """Sodan's own Node, as setup unpacks it: ~/.sodan/runtime/node/bin/node."""
    return executable(home / ".sodan" / "runtime" / "node" / "bin" / "node", "#!/bin/sh\nexit 0\n")


def sodan_kbdd(home: Path, with_node: bool = True) -> Path:
    """kbdd in Sodan's own npm prefix that, like the real launcher, fails without `node` on PATH, then answers as the fake kbdd."""
    if with_node:
        sodan_node(home)
    launcher = f'#!/bin/sh\ncommand -v node >/dev/null || exit 3\nexec "{sys.executable}" "{FAKE}" "$@"\n'
    return executable(home / ".sodan" / "runtime" / "kbdd" / "bin" / "kbdd", launcher)


def test_kbdd_on_path_is_used_by_its_path(tmp_path):
    # By its path, not its name: a PATH with Sodan's Node first must not find another kbdd than the one found here.
    assert kbdd_command.find(tmp_path, which=lambda name: "/usr/local/bin/kbdd") == (["/usr/local/bin/kbdd"], {})


def test_sodans_own_kbdd_wins_over_one_on_path(tmp_path):
    # Setup installs its own only when the one on PATH is too old or absent; then the one on PATH would shadow the update.
    kbdd = sodan_kbdd(tmp_path)
    assert kbdd_command.find(tmp_path, which=lambda name: "/usr/local/bin/kbdd")[0] == [str(kbdd)]


def test_kbdd_under_sodan_runtime_comes_with_its_node_on_path(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", SYSTEM_PATH)
    kbdd = sodan_kbdd(tmp_path)
    found = kbdd_command.find(tmp_path, which=lambda name: None)
    node = tmp_path / ".sodan" / "runtime" / "node" / "bin"
    assert found == ([str(kbdd)], {"PATH": f"{node}{os.pathsep}{SYSTEM_PATH}"})


def test_kbdd_on_path_runs_under_sodans_node_when_there_is_one(tmp_path, monkeypatch):
    # kbdd's launcher starts with `#!/usr/bin/env node`; a node first on the user's PATH may be older than kbdd needs.
    monkeypatch.setenv("PATH", SYSTEM_PATH)
    sodan_node(tmp_path)
    node = tmp_path / ".sodan" / "runtime" / "node" / "bin"
    assert kbdd_command.find(tmp_path, which=lambda name: "/usr/local/bin/kbdd") == (
        ["/usr/local/bin/kbdd"],
        {"PATH": f"{node}{os.pathsep}{SYSTEM_PATH}"},
    )


def test_sodans_kbdd_installed_with_a_system_node_adds_nothing_to_path(tmp_path):
    kbdd = sodan_kbdd(tmp_path, with_node=False)  # setup used the fit system node, which PATH already finds
    assert kbdd_command.find(tmp_path, which=lambda name: None) == ([str(kbdd)], {})


def test_no_kbdd_anywhere_is_none(tmp_path):
    sodan_node(tmp_path)
    assert kbdd_command.find(tmp_path, which=lambda name: None) is None


def test_client_without_kbdd_raises_unavailable(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    with pytest.raises(KbddUnavailable, match="not found"), KbddClient():
        pass


@pytest.fixture
def only_under_sodan(tmp_path, monkeypatch):
    """A home whose only kbdd is under ~/.sodan/runtime, and a PATH with no kbdd and no node."""
    data_file = tmp_path / "fake-kbdd.json"
    data_file.write_text(json.dumps({"bases": [{"name": "me", "declares": "me", "root": "/tmp/me"}]}))
    sodan_kbdd(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", SYSTEM_PATH)
    monkeypatch.setenv("FAKE_KBDD_DATA", str(data_file))
    return tmp_path


def test_client_reaches_kbdd_installed_only_under_sodan(only_under_sodan):
    with KbddClient() as kbdd:
        assert [b["name"] for b in kbdd.call("bases")["bases"]] == ["me"]


def test_client_with_a_command_runs_that_command(only_under_sodan):
    with KbddClient(command=(sys.executable, str(FAKE))) as kbdd:
        assert kbdd.call("bases")["bases"][0]["name"] == "me"


def mcp_launcher(env: dict) -> subprocess.CompletedProcess:
    hello = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}}}
    script = PLUGIN / "scripts" / "kbdd_mcp.py"
    return subprocess.run([sys.executable, str(script)], input=json.dumps(hello) + "\n", capture_output=True, text=True, env=env, timeout=20)


def test_mcp_launcher_starts_kbdd_found_under_sodan(only_under_sodan):
    answer = mcp_launcher(dict(os.environ))
    assert answer.returncode == 0, answer.stderr
    assert json.loads(answer.stdout.splitlines()[0])["result"]["serverInfo"]["name"] == "fake-kbdd"


def test_mcp_launcher_without_kbdd_says_setup_installs_it(tmp_path):
    answer = mcp_launcher({"HOME": str(tmp_path), "PATH": SYSTEM_PATH})
    assert answer.returncode == 1
    assert "setup" in answer.stderr and "kbdd" in answer.stderr
