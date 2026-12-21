"""The decisions command, as the main session and the wrap-up skill call it."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
import sodan_state as state

SCRIPT = Path(__file__).resolve().parents[2] / "plugin" / "scripts" / "decisions.py"
ENTRY = {"kind": "decision", "title": "MIT", "decision": "MIT", "reason": "reach", "rejected": [], "base": "team-notes", "words": "MIT подходит"}


def run(*args, stdin=None):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, input=stdin)


@pytest.fixture
def session(plugin_data):
    """Session s1 as the session-start hook leaves it: its metadata is on disk."""
    state.write_meta("s1", cwd="/tmp", started_at=state.now())
    return "s1"


def test_add_prints_index(session):
    first = run("add", "--session", "s1", "--json", json.dumps(ENTRY))
    second = run("add", "--session", "s1", "--json", json.dumps(ENTRY))
    assert (first.returncode, first.stdout.strip()) == (0, "0")
    assert second.stdout.strip() == "1"


def test_list_unwritten_after_mark(session):
    run("add", "--session", "s1", "--json", json.dumps(ENTRY))
    run("add", "--session", "s1", "--json", json.dumps({**ENTRY, "title": "Sodan"}))
    assert run("mark", "--session", "s1", "--index", "0", "--where", "team-notes PR-7").returncode == 0
    lines = [json.loads(line) for line in run("list", "--session", "s1", "--unwritten").stdout.splitlines()]
    assert [(e["index"], e["title"]) for e in lines] == [(1, "Sodan")]


def test_add_rejects_unknown_kind(session):
    result = run("add", "--session", "s1", "--json", json.dumps({**ENTRY, "kind": "idea"}))
    assert result.returncode == 2
    assert run("list", "--session", "s1").stdout == ""


NOTE = {"kind": "note", "title": "Work and situation", "base": "me", "path": "profile/work.md"}


@pytest.mark.parametrize("missing", ["base", "path"])
def test_a_note_entry_needs_base_and_path(session, missing):
    """Wrap-up commits the file a note entry names: without its base and path the file would stay on disk, never committed."""
    entry = {k: v for k, v in NOTE.items() if k != missing}
    result = run("add", "--session", "s1", "--json", json.dumps(entry))
    assert (result.returncode, result.stderr.strip()) == (2, "a note entry needs the base and the path of the note written")
    assert run("list", "--session", "s1").stdout == ""


@pytest.mark.parametrize("path", ["/Users/x/me/profile/work.md", "../other/profile/work.md"])
def test_a_note_entry_needs_a_path_inside_the_base(session, path):
    """The path is relative to the base, as kbdd's save_note takes it; wrap-up joins it to the base's root or its worktree."""
    result = run("add", "--session", "s1", "--json", json.dumps({**NOTE, "path": path}))
    assert (result.returncode, result.stderr.strip()) == (2, f"a note's path is relative to its base and stays inside it: {path}")
    assert run("list", "--session", "s1").stdout == ""


def test_a_note_entry_is_listed_and_marked(session):
    assert run("add", "--session", "s1", "--json", json.dumps(NOTE)).stdout.strip() == "0"
    assert run("add", "--session", "s1", "--json", json.dumps({**NOTE, "title": "Goals", "path": "profile/goals.md"})).returncode == 0
    listed = [json.loads(line) for line in run("list", "--session", "s1", "--unwritten").stdout.splitlines()]
    assert listed[0] == {"index": 0, **NOTE, "time": listed[0]["time"], "written": None}
    assert run("mark", "--session", "s1", "--index", "0", "--where", "me 1a2b3c4").returncode == 0
    left = [json.loads(line) for line in run("list", "--session", "s1", "--unwritten").stdout.splitlines()]
    assert [(e["index"], e["path"]) for e in left] == [(1, "profile/goals.md")]


def test_add_refuses_a_session_the_start_hook_never_saw(session):
    result = run("add", "--session", "s1-typo", "--json", json.dumps(ENTRY))
    assert result.returncode == 2
    assert "unknown session s1-typo" in result.stderr
    assert not state.session_dir("s1-typo").exists()


def test_mark_refuses_a_negative_index(session):
    run("add", "--session", "s1", "--json", json.dumps(ENTRY))
    run("add", "--session", "s1", "--json", json.dumps({**ENTRY, "title": "Sodan"}))
    result = run("mark", "--session", "s1", "--index", "-1", "--where", "dropped")
    assert result.returncode == 2
    assert "no entry -1" in result.stderr
    assert [e["written"] for e in state.read_entries("s1")] == [None, None]


def test_mark_refuses_an_index_past_the_end(session):
    run("add", "--session", "s1", "--json", json.dumps(ENTRY))
    result = run("mark", "--session", "s1", "--index", "5", "--where", "dropped")
    assert (result.returncode, result.stderr.strip()) == (2, "no entry 5 in session s1: it has 1")


def test_add_refuses_json_that_does_not_parse(session):
    result = run("add", "--session", "s1", "--json", "{kind: decision")
    assert result.returncode == 2
    assert "Traceback" not in result.stderr
    assert "--json must be one JSON object" in result.stderr


def test_add_refuses_json_that_is_not_an_object(session):
    result = run("add", "--session", "s1", "--json", json.dumps([ENTRY]))
    assert result.returncode == 2
    assert "Traceback" not in result.stderr
    assert "--json must be one JSON object" in result.stderr


def test_add_reads_the_entry_from_stdin(session):
    """--json - keeps the entry out of the shell's quoting, so the user's words may hold any quote."""
    words = "it's the user's \"yes\" and `$HOME`"
    result = run("add", "--session", "s1", "--json", "-", stdin=json.dumps({**ENTRY, "words": words}))
    assert (result.returncode, result.stdout.strip()) == (0, "0")
    assert state.read_entries("s1")[0]["words"] == words


def test_rules_show_the_stdin_form():
    """The main session copies the command from the session rules, so the form shown there must survive an apostrophe."""
    rules = (SCRIPT.parents[1] / "base" / "rules" / "session.md").read_text()
    assert "--json - <<'EOF'" in rules
    assert "--json '<entry>'" not in rules
