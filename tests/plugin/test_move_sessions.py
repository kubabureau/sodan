"""The session files move from the plugin's data folder to ~/.sodan at the first session start, and no decision is lost on the way.

Claude Code deletes the plugin's data folder when the plugin or its marketplace is removed. A session that began before the
update still has that folder in its context, so the old place stays reachable through a link.
"""

import errno
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import move_sessions as move
import pytest
import sodan_state as state

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"


def entry(title, written=None):
    return {"kind": "decision", "title": title, "base": "me", "time": f"2026-12-20T10:00:0{len(title)}+02:00", "written": written}


def old_session(root, session_id, entries, **meta):
    """A session's folder as 0.3.0 left it."""
    folder = root / "sessions" / session_id
    folder.mkdir(parents=True)
    (folder / "decisions.jsonl").write_text("".join(json.dumps(e) + "\n" for e in entries))
    (folder / "meta.json").write_text(json.dumps(meta))
    return folder


def titles(session_id):
    return [e["title"] for e in state.read_entries(session_id)]


def start(cwd, session_id="NOW"):
    data = {"session_id": session_id, "cwd": str(cwd), "transcript_path": str(cwd / f"{session_id}.jsonl")}
    hook = PLUGIN / "hooks" / "session_start.py"
    return subprocess.run([sys.executable, str(hook)], input=json.dumps(data), capture_output=True, text=True)


def decisions(data, *args):
    script = PLUGIN / "scripts" / "decisions.py"
    return subprocess.run([sys.executable, str(script), args[0], "--data", str(data), *args[1:]], capture_output=True, text=True)


def test_the_files_move_and_the_old_place_links_to_the_new_one(plugin_data, sodan_data):
    old_session(plugin_data, "S", [entry("a")], cwd="/p")
    move.move_sessions(plugin_data)
    assert titles("S") == ["a"]
    assert not (sodan_data / "sessions").is_symlink()
    assert (plugin_data / "sessions").is_symlink()
    assert (plugin_data / "sessions").resolve() == (sodan_data / "sessions").resolve()


def test_a_second_move_changes_nothing(plugin_data):
    old_session(plugin_data, "S", [entry("a")])
    move.move_sessions(plugin_data)
    move.move_sessions(plugin_data)
    assert titles("S") == ["a"]


def test_removing_the_plugins_data_folder_keeps_the_decisions(plugin_data):
    old_session(plugin_data, "S", [entry("a")])
    move.move_sessions(plugin_data)
    shutil.rmtree(plugin_data)  # what Claude Code does when the plugin or its marketplace is removed
    assert titles("S") == ["a"]


def test_sessions_already_in_the_new_place_stay_beside_the_moved_ones(plugin_data):
    state.append_entry("NEW", {"kind": "decision", "title": "n"})
    old_session(plugin_data, "OLD", [entry("o")])
    move.move_sessions(plugin_data)
    assert (titles("NEW"), titles("OLD")) == (["n"], ["o"])
    assert (plugin_data / "sessions").is_symlink()


def test_a_session_in_both_places_keeps_the_entries_of_both(plugin_data, sodan_data):
    old_session(sodan_data, "S", [entry("a"), entry("bb")])
    old_session(plugin_data, "S", [entry("a", written="me PR-1"), entry("ccc")])
    move.move_sessions(plugin_data)
    assert [(e["title"], e["written"]) for e in state.read_entries("S")] == [("a", "me PR-1"), ("bb", None), ("ccc", None)]


@pytest.mark.parametrize("newer", ["old place", "new place"])
def test_a_session_in_both_places_takes_the_newer_metadata(plugin_data, sodan_data, newer):
    # The end hook of a session updated by /reload-plugins may write in the new place before the first move.
    there = old_session(sodan_data, "S", [], ended_at="new place") / "meta.json"
    here = old_session(plugin_data, "S", [], ended_at="old place", cwd="/p") / "meta.json"
    os.utime(there if newer == "old place" else here, (1, 1))
    move.move_sessions(plugin_data)
    assert state.read_meta("S") == {"cwd": "/p", "ended_at": newer}


def test_a_session_in_both_places_keeps_its_panel(plugin_data, sodan_data):
    old_session(sodan_data, "S", [])
    (old_session(plugin_data, "S", []) / "stream.json").write_text('{"path": "/s.md", "roles": {}}')
    move.move_sessions(plugin_data)
    assert state.stream_for("S") == (Path("/s.md"), {})


def test_the_files_move_to_another_volume(plugin_data, monkeypatch):
    rename = os.rename

    def refuse(source, target, **kwargs):
        if Path(source).is_relative_to(plugin_data):
            raise OSError(errno.EXDEV, "Cross-device link")
        rename(source, target, **kwargs)

    monkeypatch.setattr(os, "rename", refuse)
    old_session(plugin_data, "S", [entry("a")])
    move.move_sessions(plugin_data)
    assert titles("S") == ["a"]
    assert (plugin_data / "sessions").is_symlink()


def test_a_link_lost_by_a_stopped_move_is_made_at_the_next_one(plugin_data, sodan_data):
    (sodan_data / "sessions").mkdir(parents=True)
    move.move_sessions(plugin_data)
    assert (plugin_data / "sessions").resolve() == (sodan_data / "sessions").resolve()


def test_the_start_moves_the_files_before_it_offers_a_wrap_up(plugin_data, tmp_path):
    old_session(plugin_data, "OLD", [entry("a")], cwd=str(tmp_path), started_at="2026-12-20T09:00:00+02:00", ended_at="2026-12-20T11:00:00+02:00")
    out = start(tmp_path)
    offers = [line for line in out.stdout.splitlines() if line.startswith("Sodan: the session OLD of ")]
    assert len(offers) == 1 and "here ended with 1 decision not yet written." in offers[0]


def test_a_session_begun_before_the_update_goes_on_in_the_old_folder(plugin_data, sodan_data, tmp_path):
    old_session(plugin_data, "LIVE", [entry("a")], cwd=str(tmp_path), started_at="2026-12-20T09:00:00+02:00", ended_at=None)
    start(tmp_path)
    added = decisions(plugin_data, "add", "--session", "LIVE", "--json", json.dumps({"kind": "decision", "title": "bb"}))
    assert (added.returncode, added.stdout.strip()) == (0, "1"), added.stderr
    assert decisions(plugin_data, "mark", "--session", "LIVE", "--index", "0", "--where", "me PR-1").returncode == 0
    listed = decisions(sodan_data, "list", "--session", "LIVE").stdout.splitlines()
    assert [(e["title"], e["written"]) for e in map(json.loads, listed)] == [("a", "me PR-1"), ("bb", None)]


def test_a_failed_move_is_said_and_does_not_stop_the_session(plugin_data, sodan_data, tmp_path):
    old = old_session(plugin_data, "S", [entry("a")]).parent
    (old / "notes.txt").write_text("not a session")  # a name taken by a file in both places: neither may be lost
    (sodan_data / "sessions").mkdir(parents=True)
    (sodan_data / "sessions" / "notes.txt").write_text("another")
    out = start(tmp_path)
    assert out.stdout.startswith("Sodan session: NOW\n")
    said = [line for line in out.stdout.splitlines() if "could not be moved" in line]
    assert len(said) == 1 and str(old) in said[0]
    assert (old / "notes.txt").read_text() == "not a session"
