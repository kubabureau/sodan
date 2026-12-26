"""What counts as a decision in a kbdd base, and reading those notes from kbdd: one rule for the session start and the journal.

A decision is a note of type `decision` or `adr` whose status is neither `superseded` (replaced) nor `resolved` (done).
Its date is the one at the start of its file name (`YYYY-MM-DD-…`), the day it was taken;
`updated` is the day of the last edit and is never used as the date.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import re
from dataclasses import dataclass

from kbdd_client import KbddClient, KbddToolError

DECISION_TYPES = {"decision", "adr"}
# A closed decision stays in its base as an archive and is not told as one that holds.
CLOSED_STATUSES = {"superseded", "resolved"}
_DATED = re.compile(r"(\d{4}-\d{2}-\d{2})")


@dataclass(frozen=True)
class Decision:
    date: str | None  # ISO date from the file name; None when the name carries no date
    base: str
    title: str
    path: str


def declares_decisions(kbdd: KbddClient, base: str) -> bool:
    """Whether the base's vocabulary has a decision type; ask this before `notes`, which can return thousands of notes."""
    types = kbdd.call("vocabulary", base=base).get("types", [])
    return bool({t["id"] if isinstance(t, dict) else t for t in types} & DECISION_TYPES)


def decisions_in(kbdd: KbddClient, base: str, *, closed: bool = False) -> list[Decision]:
    """The decisions of one base that declares a decision type, in kbdd's order."""
    return decisions_among(notes=kbdd.call("notes", base=base)["notes"], base=base, closed=closed)


def decisions_among(*, notes: list[dict], base: str, closed: bool = False) -> list[Decision]:
    """The decisions among a base's notes, as kbdd's `notes` answers them: those that hold, or the closed ones."""
    found = []
    for note in notes:
        if note["type"] in DECISION_TYPES and (note.get("status") in CLOSED_STATUSES) is closed:
            dated = _DATED.match(note["path"].rsplit("/", 1)[-1])
            found.append(Decision(dated.group(1) if dated else None, base, note["title"], note["path"]))
    return found


def read_decisions(kbdd: KbddClient, bases: list[str]) -> tuple[list[str], list[Decision]]:
    """The named bases that declare a decision type, and their decisions.

    A base whose tools fail is skipped, so it cannot hide the others. The bases are returned too because a base
    that declares decisions may still have none, and the journal looks for its open PRs all the same.
    """
    declared: list[str] = []
    found: list[Decision] = []
    for base in bases:
        try:
            if not declares_decisions(kbdd, base):
                continue
            found += decisions_in(kbdd, base)
        except KbddToolError:
            continue
        declared.append(base)
    return declared, found


def newest_first(decisions: list[Decision], first_base: str | None = None) -> list[Decision]:
    """Dated decisions only, newest first; within a day `first_base` first, then titles A to Z, ignoring case.

    kbdd gives only the date, so nothing orders a day by time; A to Z at least makes the order predictable. Three stable
    sorts, last key first, because one reverse sort on (date, base, title) would reverse the titles too.
    """
    ordered = sorted((d for d in decisions if d.date), key=lambda d: d.title.casefold())
    if first_base is not None:
        ordered.sort(key=lambda d: d.base != first_base)
    ordered.sort(key=lambda d: d.date, reverse=True)
    return ordered
