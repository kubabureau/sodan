"""The plugin's files run as Claude Code runs them, by their own shebang, here on the system's python3.

The other tests call sys.executable, the project's Python. Here the files are run directly, with the system PATH in
place of the user's, so a lost exec bit, a broken shebang or syntax newer than the system python3 (3.9 on macOS) fails.
"""

import json
import subprocess
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
SYSTEM_PATH = "/usr/bin:/bin"

pytestmark = pytest.mark.skipif(not Path("/usr/bin/python3").exists(), reason="no system python3 at /usr/bin")


def run_file(path, *args, home, stdin="", env_extra=None):
    # The home and kbdd's registry are the test's, never the user's: `home` has no default, so no run can leave it out.
    env = {"PATH": SYSTEM_PATH, "HOME": str(home), "KBDD_HOME": str(home / ".kbdd"), **(env_extra or {})}
    return subprocess.run([str(path), *args], input=stdin, capture_output=True, text=True, env=env)


def test_start_hook_then_decisions_run_by_their_shebang(tmp_path):
    data = tmp_path / "plugin-data"
    hook_input = {"session_id": "S1", "cwd": str(tmp_path), "transcript_path": str(tmp_path / "log.jsonl")}
    env_extra = {"CLAUDE_PLUGIN_DATA": str(data)}
    start = run_file(PLUGIN / "hooks" / "session_start.py", home=tmp_path, stdin=json.dumps(hook_input), env_extra=env_extra)
    assert "sodan session: S1" in start.stdout, start.stderr

    script = PLUGIN / "scripts" / "decisions.py"
    entry = {"kind": "decision", "title": "t", "base": "me", "words": "it's fine"}
    added = run_file(script, "add", "--data", str(data), "--session", "S1", "--json", "-", home=tmp_path, stdin=json.dumps(entry))
    assert (added.returncode, added.stdout.strip()) == (0, "0"), added.stderr
    listed = run_file(script, "list", "--data", str(data), "--session", "S1", home=tmp_path)
    assert json.loads(listed.stdout)["words"] == "it's fine"


def test_the_start_hook_runs_in_a_home_and_a_registry_of_the_test(tmp_path):
    """The hook starts the kbdd it finds under the home, and kbdd reads the machine's registry: neither may be the user's own.

    A kbdd planted in the test's home records the environment it starts in; a run with the real home never reaches it."""
    home, seen = tmp_path / "home", tmp_path / "seen"
    kbdd = home / ".sodan" / "runtime" / "kbdd" / "bin" / "kbdd"
    kbdd.parent.mkdir(parents=True)
    kbdd.write_text(f'#!/bin/sh\necho "$HOME|$KBDD_HOME" > "{seen}"\n')
    kbdd.chmod(0o755)
    hook_input = {"session_id": "S1", "cwd": str(tmp_path), "transcript_path": str(tmp_path / "log.jsonl")}
    env_extra = {"CLAUDE_PLUGIN_DATA": str(tmp_path / "plugin-data")}
    start = run_file(PLUGIN / "hooks" / "session_start.py", home=home, stdin=json.dumps(hook_input), env_extra=env_extra)
    assert "sodan session: S1" in start.stdout, start.stderr
    assert seen.exists(), "the hook did not look for kbdd in the test's home"
    assert seen.read_text().strip() == f"{home}|{home / '.kbdd'}"


def test_stream_runs_by_its_shebang(tmp_path):
    stream = tmp_path / "stream.md"
    stream.write_text("# Panel stream\n\n")
    result = run_file(PLUGIN / "scripts" / "stream.py", "append", "--stream", str(stream), "--role", "facts", "--event", "took", home=tmp_path)
    assert result.returncode == 0, result.stderr
    assert "facts — took" in stream.read_text()


def test_starter_base_runs_by_its_shebang(tmp_path):
    result = run_file(
        PLUGIN / "scripts" / "starter_base.py", "make", "--target", str(tmp_path / "me"), "--name", "me", "--language", "ru", home=tmp_path
    )
    assert result.returncode == 0, result.stderr
    assert "language: ru" in (tmp_path / "me" / ".kbdd" / "data" / "base.yaml").read_text(encoding="utf-8")


def test_mcp_launcher_runs_by_its_shebang(tmp_path):
    # An empty home and the system PATH: no kbdd anywhere, so the launcher must say so, on the system's python3.
    result = run_file(PLUGIN / "scripts" / "kbdd_mcp.py", home=tmp_path)
    assert result.returncode == 1
    assert "sodan's setup" in result.stderr


def test_setup_runs_by_its_shebang(tmp_path):
    # --help imports every step module, so syntax newer than the system python3 fails here; it reads nothing of the machine.
    result = run_file(PLUGIN / "scripts" / "setup.py", "--help", home=tmp_path)
    assert result.returncode == 0, result.stderr
    assert "plan" in result.stdout and "apply" in result.stdout
