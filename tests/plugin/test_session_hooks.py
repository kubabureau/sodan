"""SessionStart and SessionEnd, run as Claude Code runs them: JSON on stdin, as Claude Code sends it, with paths swapped in."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import sodan_state as state

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
FIXTURES = Path(__file__).parent / "fixtures" / "hooks"


def hook_input(name, **overrides):
    data = json.loads((FIXTURES / f"{name}.json").read_text())
    data.update(overrides)
    return data


def run(script, data, env_extra=None, drop_data=False):
    env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(PLUGIN), **(env_extra or {})}
    if drop_data:
        env.pop("CLAUDE_PLUGIN_DATA", None)
    return subprocess.run([sys.executable, str(PLUGIN / "hooks" / script)], input=json.dumps(data), capture_output=True, text=True, env=env)


def test_start_prints_session_and_rules(plugin_data, tmp_path):
    log = tmp_path / "now.jsonl"
    log.write_text("{}")
    out = run("session_start.py", hook_input("sessionstart", session_id="NOW", cwd=str(tmp_path), transcript_path=str(log)))
    assert out.returncode == 0
    lines = out.stdout.splitlines()
    assert lines[0] == "Sodan session: NOW"
    assert lines[1] == f"Sodan plugin: {PLUGIN}"
    assert lines[2] == f"Sodan data: {plugin_data}"
    assert lines[3].startswith(f"Sodan rules: {PLUGIN / 'base' / 'rules' / 'session.md'}")
    assert state.read_meta("NOW")["cwd"] == str(tmp_path)


def pending(session_id, cwd, n=2):
    for _ in range(n):
        state.append_entry(session_id, {"kind": "decision", "title": "t", "base": "me"})
    state.write_meta(session_id, cwd=str(cwd), started_at="2026-11-18T14:20:00Z", ended_at="2026-11-18T15:00:00Z")


def test_start_offers_same_folder_pending(plugin_data, tmp_path):
    pending("OLD", tmp_path)
    out = run("session_start.py", hook_input("sessionstart", session_id="NOW", cwd=str(tmp_path), transcript_path=str(tmp_path / "x")))
    assert "Sodan: the session OLD of 2026-11-18 14:20 here ended with 2 decisions not yet written. Offer its wrap-up." in out.stdout


def test_start_counts_other_folders(plugin_data, tmp_path):
    other = tmp_path / "client"
    other.mkdir()
    pending("CLIENT", other)
    out = run("session_start.py", hook_input("sessionstart", session_id="NOW", cwd=str(tmp_path), transcript_path=str(tmp_path / "x")))
    assert "Sodan: 1 more in other folders." in out.stdout
    assert "CLIENT" not in out.stdout and "the session of" not in out.stdout


def test_start_silent_without_session_id(plugin_data, tmp_path):
    data = hook_input("sessionstart", cwd=str(tmp_path))
    del data["session_id"]
    out = run("session_start.py", data)
    assert (out.returncode, out.stdout) == (0, "")


def test_start_exits_zero_without_plugin_data(tmp_path):
    out = run("session_start.py", hook_input("sessionstart", cwd=str(tmp_path)), drop_data=True)
    assert (out.returncode, out.stdout) == (0, "")


def test_start_exits_zero_on_garbage_input(plugin_data):
    env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(PLUGIN)}
    out = subprocess.run([sys.executable, str(PLUGIN / "hooks" / "session_start.py")], input="not json", capture_output=True, text=True, env=env)
    assert (out.returncode, out.stdout) == (0, "")


def test_start_removes_sessions_whose_log_is_gone(plugin_data, tmp_path):
    state.write_meta("GONE", cwd=str(tmp_path), transcript_path=str(tmp_path / "deleted.jsonl"))
    run("session_start.py", hook_input("sessionstart", session_id="NOW", cwd=str(tmp_path), transcript_path=str(tmp_path / "x")))
    assert not state.session_dir("GONE").exists()


def test_end_writes_ended_at_under_budget(plugin_data, tmp_path):
    started = time.monotonic()
    out = run("session_end.py", hook_input("sessionend", session_id="NOW", cwd=str(tmp_path), transcript_path=str(tmp_path / "x")))
    elapsed = time.monotonic() - started
    assert out.returncode == 0
    assert state.read_meta("NOW")["ended_at"]
    assert elapsed < 0.5


def test_start_says_one_decision_in_the_singular(plugin_data, tmp_path):
    pending("OLD", tmp_path, n=1)
    out = run("session_start.py", hook_input("sessionstart", session_id="NOW", cwd=str(tmp_path), transcript_path=str(tmp_path / "x")))
    assert "here ended with 1 decision not yet written." in out.stdout
