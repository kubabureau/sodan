"""Moves the session files from the plugin's data folder, where they lived up to 0.3.0, to Sodan's own folder.

Claude Code deletes the plugin's data folder when the plugin or its marketplace is removed. The old place becomes a link to the
new one: a session that began before the update has the old path in its context and runs the old scripts, and through the link
it reads and writes the same files. Removing the plugin removes the link, not what it points at.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import fcntl
import json
import os
import shutil
from pathlib import Path

import sodan_state as state

LOCK = "sessions.lock"
FINDER_FILE = ".DS_Store"


def move_sessions(plugin_data: Path) -> None:
    """Move `<plugin_data>/sessions` into Sodan's folder and leave a link. An OSError leaves the rest for the next call."""
    old, new = plugin_data / "sessions", state.data_dir() / "sessions"
    if old.is_symlink():
        return
    new.parent.mkdir(parents=True, exist_ok=True)
    with open(new.parent / LOCK, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)  # two sessions may start at once
        if old.is_symlink():
            return
        if old.is_dir():
            _move(old, new)
        new.mkdir(exist_ok=True)
        plugin_data.mkdir(parents=True, exist_ok=True)
        os.symlink(new, old)


def _move(old: Path, new: Path) -> None:
    if not new.exists():
        shutil.move(str(old), str(new))  # one rename, or a copy when the two folders are on different volumes
        return
    for source in list(old.iterdir()):
        target = new / source.name
        if not target.exists():
            shutil.move(str(source), str(target))
        elif source.is_dir() and target.is_dir():
            _merge(source, target)
        elif source.name == FINDER_FILE:
            source.unlink()
    old.rmdir()  # refuses a folder that still holds something, so nothing is lost in silence


def _merge(source: Path, target: Path) -> None:
    """Join two folders of one session: every entry of both, a written mark over none, and the newer metadata on top."""
    with state.locked(target.name):
        _merge_entries(source, target)
        _merge_meta(source, target)
        for file in source.iterdir():
            if not (target / file.name).exists():
                shutil.move(str(file), str(target / file.name))
    shutil.rmtree(source)


def _merge_entries(source: Path, target: Path) -> None:
    entries = state.entries_in(target / state.DECISIONS)
    known = {_identity(e): e for e in entries}
    for entry in state.entries_in(source / state.DECISIONS):
        same = known.get(_identity(entry))
        if same is None:
            entries.append(entry)
        elif same.get("written") is None:
            same["written"] = entry.get("written")
    if entries:
        state.write_entries(target, entries)


def _identity(entry: dict) -> str:
    return json.dumps({k: v for k, v in entry.items() if k != "written"}, sort_keys=True)


def _merge_meta(source: Path, target: Path) -> None:
    ours, theirs = source / state.META, target / state.META
    if not ours.exists() or not theirs.exists():
        return  # the only one there is, if any, is moved with the other files
    older, newer = sorted([ours, theirs], key=lambda path: path.stat().st_mtime)
    state.write_atomically(theirs, json.dumps({**state.meta_in(older), **state.meta_in(newer)}, ensure_ascii=False))
