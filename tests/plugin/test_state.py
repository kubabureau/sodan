"""The plugin's state: a session's decision file, its metadata, and which ended sessions still wait for a wrap-up."""

import json
import os

import sodan_state as state


def decision(title="MIT"):
    return {"kind": "decision", "title": title, "decision": "d", "reason": "r", "rejected": [], "base": "me", "words": "yes"}


def ended_session(session_id, cwd, entries, written=()):
    for i, e in enumerate(entries):
        state.append_entry(session_id, e)
        if i in written:
            state.mark_written(session_id, i, "me PR-1")
    state.write_meta(session_id, cwd=str(cwd), started_at=f"2026-11-1{len(session_id)}T10:00:00Z", ended_at="2026-11-19T11:00:00Z")


def test_append_then_read_keeps_order_and_marks_unwritten(plugin_data):
    assert state.append_entry("s1", decision("a")) == 0
    assert state.append_entry("s1", decision("b")) == 1
    entries = state.read_entries("s1")
    assert [e["title"] for e in entries] == ["a", "b"]
    assert all(e["written"] is None and e["time"] for e in entries)


def test_truncated_last_line_is_skipped(plugin_data):
    state.append_entry("s1", decision("a"))
    with open(state.session_dir("s1") / "decisions.jsonl", "a") as f:
        f.write('{"kind": "deci')
    assert [e["title"] for e in state.read_entries("s1")] == ["a"]


def test_mark_written_sets_where(plugin_data):
    state.append_entry("s1", decision("a"))
    state.append_entry("s1", decision("b"))
    state.mark_written("s1", 1, "team-notes https://github.com/x/y/pull/7")
    entries = state.read_entries("s1")
    assert entries[0]["written"] is None
    assert entries[1]["written"] == "team-notes https://github.com/x/y/pull/7"


def test_pending_sessions_same_folder_only(plugin_data, tmp_path):
    p, q = tmp_path / "p", tmp_path / "q"
    p.mkdir()
    q.mkdir()
    ended_session("A", p, [decision(), decision()])
    ended_session("B", q, [decision()])
    ended_session("C", p, [decision()], written={0})
    state.append_entry("D", decision())
    state.write_meta("D", cwd=str(p), started_at="2026-11-19T12:00:00Z")
    same, others = state.pending_sessions(str(p), exclude="X")
    assert [s.session_id for s in same] == ["A"]
    assert same[0].unwritten == 2
    assert others == 1


def test_pending_sessions_resolves_symlinks(plugin_data, tmp_path):
    p = tmp_path / "p"
    p.mkdir()
    link = tmp_path / "link"
    os.symlink(p, link)
    ended_session("A", link, [decision()])
    same, _ = state.pending_sessions(str(p), exclude="X")
    assert [s.session_id for s in same] == ["A"]


def test_pending_sessions_at_most_three_oldest_first(plugin_data, tmp_path):
    p = tmp_path / "p"
    p.mkdir()
    for sid in ["a", "bb", "ccc", "dddd"]:
        ended_session(sid, p, [decision()])
    same, others = state.pending_sessions(str(p), exclude="X")
    assert [s.session_id for s in same] == ["a", "bb", "ccc"]
    assert others == 0


def test_pending_sessions_excludes_the_current_session(plugin_data, tmp_path):
    p = tmp_path / "p"
    p.mkdir()
    ended_session("A", p, [decision()])
    assert state.pending_sessions(str(p), exclude="A") == ([], 0)


def test_data_dir_unset_returns_none(monkeypatch):
    monkeypatch.delenv("CLAUDE_PLUGIN_DATA", raising=False)
    assert state.data_dir() is None


def test_meta_is_merged_not_replaced(plugin_data):
    state.write_meta("s1", cwd="/p", started_at="t0")
    state.write_meta("s1", ended_at="t1")
    assert state.read_meta("s1") == {"cwd": "/p", "started_at": "t0", "ended_at": "t1"}
    assert json.loads((state.session_dir("s1") / "meta.json").read_text())["ended_at"] == "t1"


def test_unended_session_with_quiet_log_counts_as_ended(plugin_data, tmp_path):
    # A session killed with SIGKILL never runs SessionEnd; a log quiet for 30 minutes ends it.
    p = tmp_path / "p"
    p.mkdir()
    log = tmp_path / "s.jsonl"
    log.write_text("{}")
    old = log.stat().st_mtime - 31 * 60
    os.utime(log, (old, old))
    state.append_entry("K", decision())
    state.write_meta("K", cwd=str(p), started_at="t0", transcript_path=str(log))
    same, _ = state.pending_sessions(str(p), exclude="X")
    assert [s.session_id for s in same] == ["K"]


def test_unended_session_with_fresh_log_is_live(plugin_data, tmp_path):
    p = tmp_path / "p"
    p.mkdir()
    log = tmp_path / "s.jsonl"
    log.write_text("{}")
    state.append_entry("L", decision())
    state.write_meta("L", cwd=str(p), started_at="t0", transcript_path=str(log))
    assert state.pending_sessions(str(p), exclude="X") == ([], 0)


def test_forget_sessions_without_log(plugin_data, tmp_path):
    log = tmp_path / "kept.jsonl"
    log.write_text("{}")
    state.write_meta("kept", cwd="/p", transcript_path=str(log))
    state.write_meta("gone", cwd="/p", transcript_path=str(tmp_path / "gone.jsonl"))
    state.write_meta("current", cwd="/p", transcript_path=str(tmp_path / "missing.jsonl"))
    assert state.forget_sessions_without_log(exclude="current") == 1
    assert state.session_dir("kept").exists()
    assert not state.session_dir("gone").exists()
    assert state.session_dir("current").exists()
