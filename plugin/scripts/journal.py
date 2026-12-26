#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# ///
"""The journal's list, read from kbdd in code, so only the list reaches the model (client-side code mode).

journal.py list [--weeks N] [--data D --session ID [--cwd DIR]]   the decisions of every base in the last N weeks (2 by default),
                                                                  the undated ones in one line, and the decisions still waiting
journal.py titles --base NAME [--closed]                          one base's decisions with their paths, for the wrap-up's check
                                                                  of an earlier note on the same subject

The journal lists every decision of every base, where the session start gives one line for a project. What counts as a decision is
decision_notes.py's rule.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import argparse
import json
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks"))

import sodan_state as state  # noqa: E402
from decision_notes import Decision, decisions_in, declares_decisions, newest_first, read_decisions  # noqa: E402
from kbdd_client import KbddClient, KbddToolError, KbddUnavailable  # noqa: E402

Runner = Callable[..., subprocess.CompletedProcess]  # subprocess.run, or a fake in the tests
# The whole conversation: `bases` once, `vocabulary` once per base, and `notes` once per base that declares a decision type. The
# time grows with the number of bases; a call takes tens of milliseconds, so the limit is far above an ordinary run.
KBDD_TIMEOUT = 30.0
GH_TIMEOUT = 20.0


def main(argv: list[str], run: Runner = subprocess.run) -> int:
    parser = argparse.ArgumentParser(prog="journal.py")
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list")
    listing.add_argument("--weeks", type=int, default=2, choices=range(1, 53), metavar="N")
    listing.add_argument("--data", help='the folder the session start printed as "sodan data:"')
    listing.add_argument("--session", help='the id the session start printed as "sodan session:"')
    listing.add_argument("--cwd", default=".", help="the session's folder, whose earlier sessions are offered for a wrap-up")
    listing.add_argument("--today", type=date.fromisoformat, default=None, help=argparse.SUPPRESS)  # for the tests
    titles = commands.add_parser("titles")
    titles.add_argument("--base", required=True)
    titles.add_argument("--closed", action="store_true", help="the archive: decisions that were replaced or are done")
    args = parser.parse_args(argv)

    try:
        with KbddClient(timeout=KBDD_TIMEOUT) as kbdd:
            if args.command == "titles":
                return print_titles(kbdd, args.base, closed=args.closed)
            bases = kbdd.call("bases")["bases"]
            declared, decisions = read_decisions(kbdd, [b["name"] for b in bases])
    except KbddUnavailable as e:
        print(f"kbdd is not reachable ({e}): the memory is missing.")
        return 1

    recorded = None
    if args.session:
        state.use_data_dir(args.data)
        recorded = unwritten_entries(args.session, args.cwd)
    roots = {b["name"]: Path(b["root"]) for b in bases if b["name"] in declared}
    prs, failed = open_journal_prs(roots, run)
    for line in render(args.weeks, args.today or date.today(), decisions, recorded, prs, failed):
        print(line)
    return 0


def print_titles(kbdd: KbddClient, base: str, *, closed: bool = False) -> int:
    try:
        if not declares_decisions(kbdd, base):
            print(f"{base} declares no decision or adr type")
            return 0
        decisions = decisions_in(kbdd, base, closed=closed)
    except KbddToolError as e:
        print(f"kbdd refused base {base}: {e}", file=sys.stderr)
        return 2
    for d in newest_first(decisions) + [d for d in decisions if not d.date]:
        print(f"{d.date or 'undated   '}  {d.title}  ({d.path})")
    return 0


def unwritten_entries(session: str, cwd: str) -> int:
    """Entries not yet written: this session's, and those of the earlier sessions the session start offers here."""
    offered, _ = state.pending_sessions(cwd, exclude=session)
    return sum(1 for e in state.read_entries(session) if e.get("written") is None) + sum(s.unwritten for s in offered)


def open_journal_prs(roots: dict[str, Path], run: Runner) -> tuple[int, list[str]]:
    """Open PRs from `journal/` branches, counted once per git repository; and the bases whose PRs could not be read.

    A base outside git, or in a repository with no remote, has no PRs.
    The branch prefix is matched here, not by a gh search qualifier, so its meaning is ours.
    """
    repos: dict[Path, list[str]] = {}
    for base, root in roots.items():
        try:
            top = Path(run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip())
            remotes = run(["git", "-C", str(top), "remote"], capture_output=True, text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            continue
        if remotes:  # a repository with no remote cannot hold a PR
            repos.setdefault(top, []).append(base)
    count, failed = 0, []
    for repo, bases in repos.items():
        try:
            out = run(
                ["gh", "pr", "list", "--state", "open", "--limit", "200", "--json", "headRefName"],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
                timeout=GH_TIMEOUT,
            )
            count += sum(1 for pr in json.loads(out.stdout) if pr["headRefName"].startswith("journal/"))
        except (OSError, subprocess.SubprocessError, ValueError, KeyError):
            failed += bases
    return count, failed


def render(weeks: int, today: date, decisions: list[Decision], recorded: int | None, prs: int, failed: list[str]) -> list[str]:
    """The lines the journal skill shows, in the shape its SKILL.md gives."""
    first_day = (today - timedelta(days=weeks * 7 - 1)).isoformat()
    dated = [d for d in newest_first(decisions) if d.date >= first_day]
    lines = [f"Decisions, last {weeks} week{'s' if weeks > 1 else ''}", ""]
    width = max((len(d.base) for d in dated), default=0)
    lines += [f"{d.date}  {d.base:<{width}}  {d.title}" for d in dated] or ["none"]
    undated = [d for d in decisions if not d.date]
    if undated:
        where = ", ".join(dict.fromkeys(d.base for d in undated))
        lines += ["", f"date unknown: {len(undated)} in {where}"]
    waiting = "recorded not counted (no --session)" if recorded is None else f"{recorded} recorded, not yet written"
    pr_part = f"{prs} in open PRs" + (f", not read in {', '.join(failed)}" if failed else "")
    lines.append(f"waiting: {waiting}; {pr_part}")
    return lines


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
