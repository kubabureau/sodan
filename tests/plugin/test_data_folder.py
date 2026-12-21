"""How the main session finds the plugin's data folder.

Claude Code gives CLAUDE_PLUGIN_DATA to hooks only, so the session-start hook prints the folder and the scripts take it as --data.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
FIXTURES = Path(__file__).parent / "fixtures" / "hooks"
ENTRY = {"kind": "decision", "title": "MIT", "decision": "MIT", "reason": "reach", "rejected": [], "base": "team-notes", "words": "MIT подходит"}


def agent_bash(script, *args):
    """Run a script as the agent's Bash does: without CLAUDE_PLUGIN_DATA."""
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PLUGIN_DATA"}
    return subprocess.run([sys.executable, str(PLUGIN / "scripts" / script), *args], capture_output=True, text=True, env=env)


def test_decisions_take_the_folder_as_data(tmp_path):
    data = tmp_path / "plugin-data"
    (data / "sessions" / "s1").mkdir(parents=True)
    (data / "sessions" / "s1" / "meta.json").write_text("{}")  # what the session-start hook leaves
    assert agent_bash("decisions.py", "add", "--data", str(data), "--session", "s1", "--json", json.dumps(ENTRY)).returncode == 0
    assert agent_bash("decisions.py", "mark", "--data", str(data), "--session", "s1", "--index", "0", "--where", "dropped").returncode == 0
    listed = agent_bash("decisions.py", "list", "--data", str(data), "--session", "s1")
    assert json.loads(listed.stdout)["written"] == "dropped"
    assert (data / "sessions" / "s1" / "decisions.jsonl").exists()


def test_stream_registers_with_data(tmp_path):
    data = tmp_path / "plugin-data"
    stream = tmp_path / "stream.md"
    stream.write_text("# s\n")
    assert agent_bash("stream.py", "register", "--data", str(data), "--session", "S", "--stream", str(stream)).returncode == 0
    assert agent_bash("stream.py", "add-role", "--data", str(data), "--session", "S", "--agent-id", "a1", "--role", "facts").returncode == 0
    assert "a1" in (data / "sessions" / "S" / "stream.json").read_text()


def test_session_start_prints_the_data_folder(plugin_data, tmp_path):
    hook_input = json.loads((FIXTURES / "sessionstart.json").read_text())
    hook_input |= {"session_id": "NOW", "cwd": str(tmp_path), "transcript_path": str(tmp_path / "x")}
    env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(PLUGIN)}
    hook = PLUGIN / "hooks" / "session_start.py"
    out = subprocess.run([sys.executable, str(hook)], input=json.dumps(hook_input), capture_output=True, text=True, env=env)
    assert f"Sodan data: {plugin_data}" in out.stdout.splitlines()


# A command the main session or a skill runs that reads or writes the data folder.
DATA_COMMAND = re.compile(r"decisions\.py[\"`]? (add|list|mark)\b|stream\.py[\"`]? (register|add-role)\b")


def test_every_documented_command_passes_data():
    missing = [
        f"{path.relative_to(PLUGIN)}:{n}"
        for path in sorted(PLUGIN.rglob("*.md"))
        for n, line in enumerate(path.read_text().splitlines(), 1)
        if DATA_COMMAND.search(line) and "--data" not in line
    ]
    assert missing == []
