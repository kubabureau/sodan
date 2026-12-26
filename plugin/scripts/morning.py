#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# ///
"""For a task that a computer runs each morning: which deadlines are near, and how the morning went.

morning.py deadlines                   prints the deadlines of the next seven days and the past ones, one line each; for a notification
morning.py report [--failed STEP ...]  keeps that the morning ran, and what failed in it; the session start tells when it did not

Both take --data as the other scripts do. The task itself is the user's: sodan installs no schedule.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks"))

import sodan_state as state  # noqa: E402
from base_reader import read_overview, to_line  # noqa: E402
from digest import render_near_deadlines  # noqa: E402
from kbdd_client import KbddClient, KbddToolError, KbddUnavailable  # noqa: E402

KBDD_TIMEOUT_S = 60.0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="morning.py")
    data = argparse.ArgumentParser(add_help=False)
    data.add_argument("--data")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("deadlines", parents=[data])
    report = commands.add_parser("report", parents=[data])
    report.add_argument("--failed", nargs="*", default=[])
    args = parser.parse_args(argv)
    state.use_data_dir(args.data)
    today = date.today()

    if args.command == "report":
        state.write_morning(ran_on=today.isoformat(), failed=[to_line(step) for step in args.failed])
        return 0

    try:
        with KbddClient(timeout=KBDD_TIMEOUT_S) as kbdd:
            overview = read_overview(kbdd=kbdd)
    except (KbddUnavailable, KbddToolError) as error:
        print(f"the deadlines are not known: {to_line(error)}", file=sys.stderr)
        return 1

    for line in render_near_deadlines(overview=overview, today=today):
        print(line)

    # What was not read may hold a deadline: the other lines are true, and the step still failed.
    for fault in overview.faults:
        print(f"not read right: {fault.place} ({fault.reason})", file=sys.stderr)

    return 1 if overview.faults else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
