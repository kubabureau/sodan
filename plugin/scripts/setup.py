#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# ///
"""Sodan's setup: the steps that install what Sodan needs, a plan of what they would change, and their apply at the user's "yes".

setup.py plan  [--json] [answers]   what would change, one step per entry; "Sodan is set up" when nothing would
setup.py apply [answers]            re-checks each step in order and applies the pending ones; stops at the first failure, exit 1

answers: --starter-folder DIR (default ~/Documents/Sodan/<name>; ~/Sodan/<name> in a home with no Documents folder) ·
         --name NAME (default me) · --language TAG (default en) · --words FILE

Setup can run any number of times: a step that is done is not in the plan, and apply checks each step again before it acts, because
the machine may have changed since the plan was shown. The setup skill (plugin/skills/setup) runs this script and talks to the user.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import TextIO

from setup_bases import StarterBase, SystemBase
from setup_block import ManagedBlock
from setup_kbdd import Kbdd
from setup_machine import Machine
from setup_model import Answers, Change, Context, Step, StepFailed
from setup_node import Node, Prerequisites

__all__ = ["KBDD_VERSION", "STEPS", "Answers", "Change", "Context", "Step", "StepFailed", "main"]

PLUGIN = Path(__file__).resolve().parents[1]
KBDD_VERSION = "0.9.0"  # the one pin of kbdd; the plan shows the changelog's `### Bases` items up to it. 0.6.0 brought section ids
# (the starter base declares them) and each base's language in `bases` (the interview reads it).

# In order; a new step is one more entry here. The bases need kbdd, and the starter base names Sodan's base as a neighbour.
STEPS: list[Step] = [Prerequisites(), Node(), Kbdd(KBDD_VERSION), SystemBase(), StarterBase(), ManagedBlock()]


class CheckFailed(Exception):
    """A step could not even say what it would change; the message names the step."""


def plan(ctx: Context, steps: list[Step]) -> list[Change]:
    changes = []
    for step in steps:
        try:
            change = step.check(ctx)
        except Exception as e:
            raise CheckFailed(f"{step.name}: {e}") from e
        if change is not None:
            changes.append(change)
    return changes


def apply(ctx: Context, steps: list[Step], out: TextIO) -> int:
    for step in steps:
        try:
            change = step.check(ctx)
            if change is None:
                print(f"{step.name}: already in place", file=out)
                continue
            step.apply(ctx)
        except Exception as e:  # a step's failure is the user's next instruction, not a traceback
            print(f"{step.name}: failed. {e}", file=out)
            return 1
        print(f"{step.name}: {change.summary} — done", file=out)
    return 0


def render(changes: list[Change]) -> str:
    if not changes:
        return "Sodan is set up"
    lines = []
    for number, change in enumerate(changes, 1):
        lines.append(f"{number}. {change.summary}")
        lines.extend(f"   {detail}" for detail in change.details)
    return "\n".join(lines)


def default_folder(home: Path, name: str) -> Path:
    """Where the starter base goes when the user names no folder: in ~/Documents, which every Mac and most Linux desktops have; in a
    home without one (a server, or a desktop that names it in another language), straight in the home. Setup makes no Documents."""
    documents = home / "Documents"
    return (documents if documents.is_dir() else home) / "Sodan" / name


def main(argv: list[str], machine: Machine | None = None, steps: list[Step] | None = None, plugin: Path = PLUGIN) -> int:
    parser = argparse.ArgumentParser(prog="setup.py")
    answers = argparse.ArgumentParser(add_help=False)
    answers.add_argument("--starter-folder", type=Path)
    answers.add_argument("--name", default="me")
    answers.add_argument("--language", default="en")
    answers.add_argument("--words", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    planning = commands.add_parser("plan", parents=[answers])
    planning.add_argument("--json", action="store_true")
    commands.add_parser("apply", parents=[answers])
    args = parser.parse_args(argv)

    machine = machine or Machine()
    steps = STEPS if steps is None else steps
    folder = args.starter_folder or default_folder(machine.home, args.name)
    ctx = Context(machine, plugin, Answers(folder.expanduser(), args.name, args.language, args.words))

    if args.command == "apply":
        return apply(ctx, steps, sys.stdout)
    try:
        changes = plan(ctx, steps)
    except CheckFailed as e:
        print(f"Setup could not check what to change. {e}")
        return 1
    print(json.dumps([asdict(c) for c in changes], ensure_ascii=False, indent=2) if args.json else render(changes))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
