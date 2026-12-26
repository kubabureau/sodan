"""Rules of the session state and of wrap-up that are easy to break, each pinned by a test."""

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
import sodan_state as state

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"


def decision(title="t"):
    return {"kind": "decision", "title": title, "base": "me"}


def test_resumed_session_is_live_again(sodan_data, tmp_path):
    state.append_entry("R", decision())
    state.write_meta("R", cwd=str(tmp_path), started_at="t0", ended_at="t1")
    log = tmp_path / "r.jsonl"
    log.write_text("{}")  # Claude Code resumes a session from its log
    data = {"session_id": "R", "cwd": str(tmp_path), "transcript_path": str(log), "source": "resume"}
    subprocess.run([sys.executable, str(PLUGIN / "hooks" / "session_start.py")], input=json.dumps(data), capture_output=True, text=True)
    assert not state.read_meta("R").get("ended_at")
    assert state.pending_sessions(str(tmp_path), exclude="OTHER") == ([], 0)


def test_session_start_runs_after_compaction():
    matchers = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]["SessionStart"][0]["matcher"].split("|")
    assert "compact" in matchers


def run_appends(session_id, n):
    code = f"import sodan_state as s\nfor i in range({n}): s.append_entry({session_id!r}, {{'kind': 'decision', 'title': str(i)}})"
    return subprocess.Popen([sys.executable, "-c", code], cwd=PLUGIN / "hooks")


def run_marks(session_id, n):
    code = f"import sodan_state as s\nfor i in range({n}): s.mark_written({session_id!r}, 0, 'x')"
    return subprocess.Popen([sys.executable, "-c", code], cwd=PLUGIN / "hooks")


def test_marking_while_appending_loses_nothing(sodan_data):
    state.append_entry("C", decision("first"))
    procs = [run_appends("C", 150), run_marks("C", 150)]
    for p in procs:
        p.wait()
    assert len(state.read_entries("C")) == 151


def test_append_after_a_truncated_line_is_readable(sodan_data):
    state.append_entry("T", decision("a"))
    with open(state.session_dir("T") / "decisions.jsonl", "a") as f:
        f.write('{"kind": "deci')
    index = state.append_entry("T", decision("b"))
    titles = [e["title"] for e in state.read_entries("T")]
    assert titles == ["a", "b"]
    assert index == 1


def test_subfolder_of_the_same_project_is_the_same_folder(sodan_data, tmp_path):
    project = tmp_path / "proj"
    (project / ".git").mkdir(parents=True)
    (project / "src").mkdir()
    state.append_entry("S", decision())
    state.write_meta("S", cwd=str(project / "src"), started_at="t0", ended_at="t1")
    same, others = state.pending_sessions(str(project), exclude="X")
    assert [s.session_id for s in same] == ["S"]
    assert others == 0


def test_folders_outside_a_project_compare_exactly(sodan_data, tmp_path):
    (tmp_path / "a" / "b").mkdir(parents=True)
    state.append_entry("S", decision())
    state.write_meta("S", cwd=str(tmp_path / "a" / "b"), started_at="t0", ended_at="t1")
    assert state.pending_sessions(str(tmp_path / "a"), exclude="X") == ([], 1)


@pytest.mark.parametrize("bad", ["../../x", "a/b", "", ".."])
def test_session_id_cannot_leave_the_data_folder(sodan_data, bad):
    with pytest.raises(ValueError):
        state.session_dir(bad)


def test_entry_time_is_local_with_offset(sodan_data):
    state.append_entry("L", decision())
    stamp = datetime.fromisoformat(state.read_entries("L")[0]["time"])
    assert stamp.utcoffset() == datetime.now().astimezone().utcoffset()
    assert stamp.date() == datetime.now().astimezone().date()


RULES = PLUGIN / "base" / "rules" / "session.md"
WRAP_UP = PLUGIN / "skills" / "wrap-up" / "SKILL.md"


def test_wrap_up_looks_for_its_own_open_pr_before_writing():
    """A wrap-up stopped between push and mark leaves a journal/ branch or PR; the next one must reuse it."""
    text = WRAP_UP.read_text()
    write = text[text.index("## 4. Write") :]
    assert 'gh pr list --search "head:journal/"' in write
    assert write.index("head:journal/") < write.index("worktree add")


def test_wrap_up_branches_from_the_fetched_default_branch():
    """The local default branch lags behind the user's merges on GitHub, so the worktree starts from the remote's."""
    text = WRAP_UP.read_text()
    assert "fetch <remote>" in text
    assert "worktree add <scratch>/journal-<base> -b journal/<date>-<slug> <remote>/<default branch>" in text


def test_handover_follows_the_users_rules_for_its_form():
    """The user's global rules set the handover's title, language and sections; the skill must not fix them."""
    hand_over = WRAP_UP.read_text().split("## 5. Hand over", 1)[1]
    assert "title, language and sections" in hand_over
    assert '"Left open"' not in hand_over


def test_what_is_known_from_another_project_stays_out_of_this_one():
    # Since the digest shows every base in every folder, this rule is what keeps one client's name out of another's commits.
    text = RULES.read_text()
    assert "does not go into the code, commits, pull requests, issues or messages of another" in text


def test_the_rules_say_how_a_deadline_is_written_told_and_closed():
    text = RULES.read_text()
    for part in ("types/deadline.md", "`save_note`", "marks a deadline with `!`", "`status: done`", "`quiet_until`", "`How to check`"):
        assert part in text, part


def test_an_edit_the_session_made_itself_is_a_note_entry_and_no_lesson(sodan_data):
    # Wrap-up makes a lesson's edit itself and stops at a file that has changes already.
    text = RULES.read_text()
    assert "`note` entry of its own, with the path `.kbdd/data/base.yaml`" in text
    assert "a `note` entry with the note's path" in text

    state.write_meta("S", cwd="/tmp")
    entry = json.dumps({"kind": "note", "title": "The base declares deadlines", "base": "me", "path": ".kbdd/data/base.yaml"})
    script = str(PLUGIN / "scripts" / "decisions.py")
    out = subprocess.run([sys.executable, script, "add", "--session", "S", "--json", entry], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
