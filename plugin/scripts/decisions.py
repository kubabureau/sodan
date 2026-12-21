#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# ///
"""The session's decision file, from the command line: the main session adds an entry at each "yes"; wrap-up lists and marks them.

decisions.py add  --session ID --json - <<'EOF'     prints the entry's index; the entry comes on stdin
decisions.py add  --session ID --json '<entry>'     the same, for an entry without an apostrophe
decisions.py list --session ID [--unwritten]         prints one JSON object per line, with its index
decisions.py mark --session ID --index N --where "<base> <PR url>"

An entry's kind is a decision, a lesson, an open question, or a note: {"kind": "note", "title", "base", "path"} records a note
already written to disk, with its path inside the base, so wrap-up commits it; add refuses a note entry without them.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import argparse
import json
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks"))

import sodan_state as state  # noqa: E402

# A `note` is a note the interview already wrote with kbdd's save_note, which does not commit: wrap-up commits it with the decisions.
KINDS = {"decision", "lesson", "question", "note"}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="decisions.py")
    # --data: the folder the session start printed as "Sodan data:"; without it, CLAUDE_PLUGIN_DATA (set for hooks only).
    data = argparse.ArgumentParser(add_help=False)
    data.add_argument("--data")
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", parents=[data])
    add.add_argument("--session", required=True)
    add.add_argument("--json", required=True, dest="entry")
    show = commands.add_parser("list", parents=[data])
    show.add_argument("--session", required=True)
    show.add_argument("--unwritten", action="store_true")
    mark = commands.add_parser("mark", parents=[data])
    mark.add_argument("--session", required=True)
    mark.add_argument("--index", required=True, type=int)
    mark.add_argument("--where", required=True)
    args = parser.parse_args(argv)
    state.use_data_dir(getattr(args, "data", None))

    if args.command == "add":
        # The session-start hook writes every session's metadata. Without it the id is mistyped, and an entry
        # written there would never be offered for a wrap-up: refuse it loudly instead of losing it.
        if not (state.session_dir(args.session) / state.META).exists():
            print(f"unknown session {args.session}: use the id the session start printed as 'Sodan session:'", file=sys.stderr)
            return 2
        # "-" reads the entry from stdin: a heredoc with a quoted marker keeps apostrophes and $ out of the shell.
        text = sys.stdin.read() if args.entry == "-" else args.entry
        try:
            entry = json.loads(text)
        except json.JSONDecodeError:
            entry = None
        if not isinstance(entry, dict):
            print("--json must be one JSON object", file=sys.stderr)
            return 2
        if entry.get("kind") not in KINDS or not entry.get("title"):
            print(f"an entry needs a title and a kind of {sorted(KINDS)}", file=sys.stderr)
            return 2
        if entry["kind"] == "note":
            refused = note_refusal(entry)
            if refused:
                print(refused, file=sys.stderr)
                return 2
        print(state.append_entry(args.session, entry))
    elif args.command == "list":
        for index, entry in enumerate(state.read_entries(args.session)):
            if args.unwritten and entry.get("written") is not None:
                continue
            print(json.dumps({"index": index, **entry}, ensure_ascii=False))
    else:
        # Python reads a negative index from the end, so -1 would mark the last entry without a word.
        count = len(state.read_entries(args.session))
        if not 0 <= args.index < count:
            print(f"no entry {args.index} in session {args.session}: it has {count}", file=sys.stderr)
            return 2
        state.mark_written(args.session, args.index, args.where)
    return 0


def note_refusal(entry: dict) -> str | None:
    """Why a note entry cannot be committed later, or None: wrap-up finds the file only by its base and its path in that base."""
    if not entry.get("base") or not entry.get("path"):
        return "a note entry needs the base and the path of the note written"
    path = PurePosixPath(entry["path"])
    if path.is_absolute() or ".." in path.parts:
        return f"a note's path is relative to its base and stays inside it: {entry['path']}"
    return None


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
