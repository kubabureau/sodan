"""When Sodan forgets a session: never while it holds an unwritten entry, and only when the session is really over.

Claude Code writes a session's log after the session start, moves it to another project folder when the session enters a git
worktree, and deletes it after some weeks. So no file at the recorded path does not mean that the session is over.
"""

from datetime import datetime, timedelta

import pytest
import sodan_state as state


def entry(title="MIT"):
    return {"kind": "decision", "title": title, "base": "me"}


def days_ago(days):
    return (datetime.now().astimezone() - timedelta(days=days)).isoformat(timespec="seconds")


@pytest.fixture
def projects(tmp_path):
    """Claude Code's folder of session logs, with the folder of one project and of its worktree."""
    root = tmp_path / "claude" / "projects"
    (root / "-app").mkdir(parents=True)
    (root / "-app--claude-worktrees-w").mkdir()
    return root


def session_with_no_log(session_id, projects, **meta):
    state.write_meta(session_id, cwd="/p", transcript_path=str(projects / "-app" / f"{session_id}.jsonl"), **meta)


def test_a_session_with_an_unwritten_entry_is_kept(plugin_data, projects):
    session_with_no_log("S", projects, ended_at=days_ago(90))
    state.append_entry("S", entry())
    assert state.forget_sessions_without_log(exclude="NOW") == 0
    assert [e["title"] for e in state.read_entries("S")] == ["MIT"]


def test_a_session_whose_entries_are_all_written_is_forgotten(plugin_data, projects):
    session_with_no_log("S", projects, ended_at=days_ago(90))
    state.append_entry("S", entry())
    state.mark_written("S", 0, "me PR-1")
    assert state.forget_sessions_without_log(exclude="NOW") == 1
    assert not state.session_dir("S").exists()


def test_a_session_whose_log_moved_to_a_worktrees_folder_is_kept(plugin_data, projects):
    session_with_no_log("S", projects, ended_at=days_ago(1))
    (projects / "-app--claude-worktrees-w" / "S.jsonl").write_text("{}")
    assert state.forget_sessions_without_log(exclude="NOW") == 0
    assert state.session_dir("S").exists()


def test_a_session_open_with_no_message_yet_is_kept(plugin_data, projects):
    # Claude Code makes the log at the first message; a session that lost its folder before it could record no decision.
    session_with_no_log("S", projects, started_at=days_ago(3), ended_at=None)
    assert state.forget_sessions_without_log(exclude="NOW") == 0
    assert state.session_dir("S").exists()


def test_a_killed_session_with_no_log_is_forgotten_after_a_month(plugin_data, projects):
    session_with_no_log("S", projects, started_at=days_ago(31), ended_at=None)
    assert state.forget_sessions_without_log(exclude="NOW") == 1


def test_a_killed_session_whose_log_is_gone_is_offered(plugin_data, projects, tmp_path):
    state.append_entry("S", entry())
    session_with_no_log("S", projects, started_at=days_ago(40), ended_at=None)
    state.write_meta("S", cwd=str(tmp_path))
    same, _ = state.pending_sessions(str(tmp_path), exclude="NOW")
    assert [s.session_id for s in same] == ["S"]


def test_a_live_session_in_a_worktree_is_not_offered(plugin_data, projects, tmp_path):
    state.append_entry("S", entry())
    session_with_no_log("S", projects, started_at=days_ago(1), ended_at=None)
    state.write_meta("S", cwd=str(tmp_path))
    (projects / "-app--claude-worktrees-w" / "S.jsonl").write_text("{}")
    assert state.pending_sessions(str(tmp_path), exclude="NOW") == ([], 0)
