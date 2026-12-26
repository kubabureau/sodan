"""Reads from kbdd what the digest of the session start tells: the project of every base, its decisions and its open deadlines.

One base that fails hides no other: what could not be read is named as a fault, because a deadline may stand in it.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

from dataclasses import dataclass, field
from pathlib import Path

from deadline_notes import DEADLINE_TYPE, BadDeadline, Deadline, is_closed, parse_deadline
from decision_notes import DECISION_TYPES, Decision, decisions_among
from kbdd_client import KbddClient, KbddToolError


@dataclass(frozen=True)
class Project:
    """What the user files bases under in kbdd. A base that is filed nowhere is a project of its own."""

    name: str
    category: str | None


@dataclass
class Overview:
    projects: dict[str, Project] = field(default_factory=dict)  # by the name of the base
    decisions: list[Decision] = field(default_factory=list)
    deadlines: list[Deadline] = field(default_factory=list)
    faults: list[str] = field(default_factory=list)
    home: str | None = None  # the base around the folder of the session


def read_overview(kbdd: KbddClient, *, folder: Path | None = None) -> Overview:
    bases = kbdd.call("bases")["bases"]
    overview = Overview(home=find_home(bases=bases, folder=folder) if folder else None)

    for base in bases:
        name = base["name"]
        overview.projects[name] = Project(name=base.get("project") or name, category=base.get("category"))

        try:
            _read_base(kbdd, name=name, overview=overview)
        except KbddToolError as error:
            overview.faults.append(f"{name}: {_first_line(error)}")

    return overview


def find_home(*, bases: list[dict], folder: Path) -> str | None:
    """The innermost base around the folder."""
    here = folder.resolve()
    roots = {base["name"]: Path(base["root"]).resolve() for base in bases}
    around = [name for name, root in roots.items() if root == here or root in here.parents]

    return max(around, key=lambda name: len(roots[name].parts), default=None)


def _read_base(kbdd: KbddClient, *, name: str, overview: Overview) -> None:
    types = {t["id"] if isinstance(t, dict) else t for t in kbdd.call("vocabulary", base=name).get("types", [])}

    # Some bases hold thousands of notes and neither a decision nor a deadline: their notes are not asked for.
    if not types & (DECISION_TYPES | {DEADLINE_TYPE}):
        return

    notes = kbdd.call("notes", base=name)["notes"]
    overview.decisions += decisions_among(notes=notes, base=name)

    for note in notes:
        if note["type"] == DEADLINE_TYPE and not is_closed(note.get("status")):
            _read_deadline(kbdd, name=name, note=note, overview=overview)


def _read_deadline(kbdd: KbddClient, *, name: str, note: dict, overview: Overview) -> None:
    path = note["path"]

    try:
        text = kbdd.call("note", base=name, path=path)["text"]
        overview.deadlines.append(parse_deadline(text=text, base=name, title=note["title"], path=path))
    except (BadDeadline, KbddToolError) as error:
        overview.faults.append(f"{name}: {path}: {_first_line(error)}")


def _first_line(error: Exception) -> str:
    return (str(error).splitlines() or ["no reason was given"])[0]
