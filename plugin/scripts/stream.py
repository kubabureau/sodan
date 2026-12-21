#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# ///
"""A panel's stream, from the command line: the conductor registers it and its roles; each role appends its lines.

stream.py register --session ID --stream <path to stream.md>
stream.py add-role --session ID --agent-id <id> --role <name>
stream.py append   --stream <path> --role <name> --event took|found|done|blocked [--file <path>]
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks"))

import sodan_state as state  # noqa: E402

EVENTS = ["took", "found", "done", "blocked"]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="stream.py")
    # --data: the folder the session start printed as "Sodan data:"; without it, CLAUDE_PLUGIN_DATA (set for hooks only).
    data = argparse.ArgumentParser(add_help=False)
    data.add_argument("--data")
    commands = parser.add_subparsers(dest="command", required=True)
    register = commands.add_parser("register", parents=[data])
    register.add_argument("--session", required=True)
    register.add_argument("--stream", required=True)
    add_role = commands.add_parser("add-role", parents=[data])
    add_role.add_argument("--session", required=True)
    add_role.add_argument("--agent-id", required=True)
    add_role.add_argument("--role", required=True)
    append = commands.add_parser("append")
    append.add_argument("--stream", required=True)
    append.add_argument("--role", required=True)
    append.add_argument("--event", required=True, choices=EVENTS)
    append.add_argument("--file", default="")
    args = parser.parse_args(argv)
    state.use_data_dir(getattr(args, "data", None))

    if args.command == "register":
        state.register_stream(args.session, str(Path(args.stream).resolve()), {})
    elif args.command == "add-role":
        state.add_stream_role(args.session, args.agent_id, args.role)
    else:
        state.append_stream_line(Path(args.stream), args.role, args.event, args.file or None)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
