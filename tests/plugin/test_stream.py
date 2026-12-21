"""A panel's stream: lines appended by roles, and the SubagentStop hook that marks a role which stopped without saying done."""

import json
import os
import subprocess
import sys
from pathlib import Path

import sodan_state as state

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"


def stop(session_id, agent_id):
    data = {"session_id": session_id, "agent_id": agent_id, "agent_type": "sodan:panel-facts", "hook_event_name": "SubagentStop"}
    env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(PLUGIN)}
    return subprocess.run(
        [sys.executable, str(PLUGIN / "hooks" / "subagent_stop.py")], input=json.dumps(data), capture_output=True, text=True, env=env
    )


def registered(tmp_path):
    stream = tmp_path / "stream.md"
    stream.write_text("# Panel stream\n\n")
    state.register_stream("S", str(stream), {"a1": "facts"})
    return stream


def test_append_and_last_event(plugin_data, tmp_path):
    stream = registered(tmp_path)
    state.append_stream_line(stream, "facts", "took", None)
    state.append_stream_line(stream, "facts", "done", "findings/x/facts.md")
    assert state.last_event(stream, "facts") == "done"
    assert state.last_event(stream, "judge") is None
    assert stream.read_text().splitlines()[-1].endswith("facts — done: findings/x/facts.md")


def test_subagent_stop_appends_stopped(plugin_data, tmp_path):
    stream = registered(tmp_path)
    state.append_stream_line(stream, "facts", "took", None)
    assert stop("S", "a1").returncode == 0
    assert stream.read_text().splitlines()[-1].endswith("facts — stopped (hook)")


def test_subagent_stop_skips_after_done(plugin_data, tmp_path):
    stream = registered(tmp_path)
    state.append_stream_line(stream, "facts", "done", "facts.md")
    stop("S", "a1")
    assert state.last_event(stream, "facts") == "done"
    assert "stopped" not in stream.read_text()


def test_subagent_stop_silent_without_registration(plugin_data, tmp_path):
    out = stop("NOPE", "a1")
    assert (out.returncode, out.stdout) == (0, "")


def test_subagent_stop_unknown_agent_id_is_silent(plugin_data, tmp_path):
    stream = registered(tmp_path)
    before = stream.read_text()
    stop("S", "zz")
    assert stream.read_text() == before


def test_roles_added_as_they_start(plugin_data, tmp_path):
    stream = registered(tmp_path)
    state.add_stream_role("S", "a2", "judge")
    path, roles = state.stream_for("S")
    assert path == stream
    assert roles == {"a1": "facts", "a2": "judge"}


def test_stream_cli_register_add_role_append(plugin_data, tmp_path):
    script = PLUGIN / "scripts" / "stream.py"
    stream = tmp_path / "stream.md"
    stream.write_text("# Panel stream\n\n")

    def run(*args):
        return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True)

    assert run("register", "--session", "S", "--stream", str(stream)).returncode == 0
    assert run("add-role", "--session", "S", "--agent-id", "a9", "--role", "opponent").returncode == 0
    assert run("append", "--stream", str(stream), "--role", "opponent", "--event", "took", "--file", "").returncode == 0
    assert state.stream_for("S")[1] == {"a9": "opponent"}
    assert state.last_event(stream, "opponent") == "took"
    assert run("append", "--stream", str(stream), "--role", "opponent", "--event", "slept").returncode == 2


def test_parallel_add_role_keeps_every_role(plugin_data, tmp_path):
    """The conductor starts the critics in parallel, so their registrations can overlap; none may be lost."""
    registered(tmp_path)
    script = PLUGIN / "scripts" / "stream.py"
    starts = [
        subprocess.Popen([sys.executable, str(script), "add-role", "--session", "S", "--agent-id", f"p{n}", "--role", f"role{n}"]) for n in range(20)
    ]
    assert [p.wait() for p in starts] == [0] * 20
    roles = state.stream_for("S")[1]
    assert sorted(roles) == sorted(["a1", *(f"p{n}" for n in range(20))])
