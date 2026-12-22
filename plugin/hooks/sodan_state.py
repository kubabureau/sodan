"""The sodan plugin's state on disk: one folder per Claude Code session, holding its decision file and its metadata.

Hooks and the plugin's scripts share this module. It uses the standard library only and never calls a model.
Layout under $CLAUDE_PLUGIN_DATA:

    sessions/<session-id>/decisions.jsonl   one JSON object per decision, lesson or open question
    sessions/<session-id>/meta.json         cwd, started_at, ended_at, transcript_path
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import fcntl
import json
import os
import re
import shutil
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

DECISIONS = "decisions.jsonl"
META = "meta.json"
LOCK = "decisions.lock"
SESSION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
MAX_OFFERS = 3
QUIET_MINUTES = 30
FORGET_DAYS = 30  # as long as Claude Code keeps a session log by default


def data_dir() -> Path | None:
    value = os.environ.get("CLAUDE_PLUGIN_DATA")
    return Path(value) if value else None


def use_data_dir(path: str | None) -> None:
    """Take the data folder from a script's --data.

    Claude Code gives CLAUDE_PLUGIN_DATA to hooks only, not to the agent's Bash,
    so the session-start hook prints the folder and the main session passes it back.
    """
    if path:
        os.environ["CLAUDE_PLUGIN_DATA"] = path


def session_dir(session_id: str) -> Path:
    """The session's folder. An id that is not a plain name is refused, so no caller can write outside the data folder."""
    if not SESSION_ID.fullmatch(session_id):
        raise ValueError(f"not a session id: {session_id!r}")
    root = data_dir()
    if root is None:
        raise RuntimeError("CLAUDE_PLUGIN_DATA is not set")
    return root / "sessions" / session_id


def now() -> str:
    """Local time with its offset: a decision's date is the user's day, not UTC's."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


@contextmanager
def _locked(session_id: str):
    """One writer at a time on a session's files: the main session appends while a wrap-up may mark, and the
    conductor registers panel roles that start in parallel."""
    folder = session_dir(session_id)
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / LOCK, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield folder
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def append_entry(session_id: str, entry: dict) -> int:
    """Append one entry, unwritten, and return its index in the file."""
    with _locked(session_id) as folder:
        index = len(read_entries(session_id))
        record = {**entry, "time": now(), "written": None}
        path = folder / DECISIONS
        # A line cut short by a killed session must not swallow the next entry.
        prefix = "\n" if path.exists() and path.stat().st_size and not path.read_bytes().endswith(b"\n") else ""
        with open(path, "a", encoding="utf-8") as f:
            f.write(prefix + json.dumps(record, ensure_ascii=False) + "\n")
    return index


def read_entries(session_id: str) -> list[dict]:
    """Every entry that parses; a line cut short by a killed session is skipped, not fatal."""
    path = session_dir(session_id) / DECISIONS
    if not path.exists():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries


def mark_written(session_id: str, index: int, where: str) -> None:
    with _locked(session_id) as folder:
        entries = read_entries(session_id)
        entries[index]["written"] = where
        text = "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries)
        _write_atomically(folder / DECISIONS, text)


def write_meta(session_id: str, **fields) -> None:
    """Merge the given fields into the session's metadata."""
    folder = session_dir(session_id)
    folder.mkdir(parents=True, exist_ok=True)
    meta = {**read_meta(session_id), **fields}
    _write_atomically(folder / META, json.dumps(meta, ensure_ascii=False))


def read_meta(session_id: str) -> dict:
    path = session_dir(session_id) / META
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


@dataclass
class SessionSummary:
    session_id: str
    started_at: str
    unwritten: int


def pending_sessions(cwd: str, exclude: str) -> tuple[list[SessionSummary], int]:
    """Ended sessions with unwritten entries: those of this folder (oldest first, at most three), and a count of the rest.

    A session of another folder is only counted, so one project's work never surfaces inside another.
    A session killed with SIGKILL never runs its end hook, so a session without `ended_at` counts as ended too when its
    session log has been quiet for QUIET_MINUTES or is gone: an entry is made after a message, so its log did exist.
    """
    here = _project_of(cwd)
    same, others = [], 0
    for session_id in _session_ids():
        if session_id == exclude:
            continue
        meta = read_meta(session_id)
        if not meta.get("ended_at") and not _log_is_quiet_or_gone(meta.get("transcript_path")):
            continue
        unwritten = _unwritten(session_id)
        if unwritten == 0:
            continue
        if _project_of(meta.get("cwd", "")) == here:
            same.append(SessionSummary(session_id, meta.get("started_at", ""), unwritten))
        else:
            others += 1
    same.sort(key=lambda s: s.started_at)
    return same[:MAX_OFFERS], others


def forget_sessions_without_log(exclude: str) -> int:
    """Remove the folders of sessions that are over and whose session log Claude Code has deleted; return how many.

    A folder with an unwritten entry always stays: it is the only record of that decision. A session that never ended may
    be open with no message yet, and its log is not made before the first one, so its folder stays for FORGET_DAYS.
    """
    removed = 0
    for session_id in _session_ids():
        if session_id == exclude:
            continue
        meta = read_meta(session_id)
        log = meta.get("transcript_path")
        if not log or _find_log(log) or _unwritten(session_id):
            continue
        if meta.get("ended_at") or _started_long_ago(meta.get("started_at")):
            shutil.rmtree(session_dir(session_id), ignore_errors=True)
            removed += 1
    return removed


def _session_ids() -> list[str]:
    root = data_dir()
    if root is None or not (root / "sessions").exists():
        return []
    return [p.name for p in (root / "sessions").iterdir() if p.is_dir() and SESSION_ID.fullmatch(p.name)]


def _unwritten(session_id: str) -> int:
    return sum(1 for e in read_entries(session_id) if e.get("written") is None)


def _find_log(recorded: str) -> Path | None:
    """The session log at its recorded path, or under the same name in another project folder.

    Claude Code moves the log when a session enters or leaves a git worktree, and no session start follows, so the
    recorded path can be old while the session goes on.
    """
    path = Path(recorded)
    if path.exists():
        return path
    try:
        folders = list(path.parent.parent.iterdir())
    except OSError:
        return None
    return next((folder / path.name for folder in folders if (folder / path.name).exists()), None)


def _log_is_quiet_or_gone(recorded: str | None) -> bool:
    if not recorded:
        return False
    log = _find_log(recorded)
    if log is None:
        return True
    try:
        return time.time() - log.stat().st_mtime > QUIET_MINUTES * 60
    except OSError:
        return False


def _started_long_ago(started_at: str | None) -> bool:
    """Whether a session started more than FORGET_DAYS ago. A start that is not known counts as long ago."""
    try:
        started = datetime.fromisoformat(started_at or "").timestamp()
    except ValueError:
        return True
    return time.time() - started > FORGET_DAYS * 24 * 3600


def _project_of(path: str) -> str:
    """The folder that names a project: the nearest folder above `path` that holds `.git`, or `path` itself."""
    folder = Path(_resolved(path))
    for candidate in [folder, *folder.parents]:
        if (candidate / ".git").exists():
            return str(candidate)
    return str(folder)


def _resolved(path: str) -> str:
    try:
        return str(Path(path).resolve())
    except OSError:
        return path


def _write_atomically(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


# A panel's stream. The conductor registers the sitting's stream.md and, as it starts each role, the role's agent id and
# name, so the SubagentStop hook can find both. Lines read "- HH:MM <role> — <event>[: <file>]".

STREAM = "stream.json"


def register_stream(session_id: str, stream_path: str, roles: dict[str, str]) -> None:
    folder = session_dir(session_id)
    folder.mkdir(parents=True, exist_ok=True)
    _write_atomically(folder / STREAM, json.dumps({"path": stream_path, "roles": roles}, ensure_ascii=False))


def add_stream_role(session_id: str, agent_id: str, role: str) -> None:
    # Read, add and write under the session lock: two roles registered at once must not drop one another.
    with _locked(session_id):
        found = stream_for(session_id)
        if found is None:
            raise RuntimeError(f"no stream is registered for session {session_id}")
        path, roles = found
        register_stream(session_id, str(path), {**roles, agent_id: role})


def stream_for(session_id: str) -> tuple[Path, dict[str, str]] | None:
    path = session_dir(session_id) / STREAM
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return Path(data["path"]), data["roles"]


def append_stream_line(path: Path, role: str, event: str, file: str | None = None) -> None:
    line = f"- {datetime.now().strftime('%H:%M')} {role} — {event}" + (f": {file}" if file else "")
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def last_event(path: Path, role: str) -> str | None:
    """The event word of the role's last line: took, found, done, blocked or stopped."""
    last = None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        parts = line.split(" — ", 1)
        head = parts[0].split()
        if len(parts) == 2 and len(head) >= 3 and head[0] == "-" and head[2] == role:
            last = parts[1].split(":", 1)[0].split()[0]
    return last
