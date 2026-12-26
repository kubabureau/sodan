"""Reads from kbdd what the digest of the session start tells: the project of every base, its decisions and its open deadlines.

One base that fails hides no other, and one that hangs hides only those after it, since the whole reading has one time limit.
What could not be read is named as a fault, because a deadline may stand in it. Text from a
base is put on one line here, since the hook prints it into the context of a model, where a line of its own could pass for sodan's.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import re
from dataclasses import dataclass, field, replace
from pathlib import Path

from deadline_notes import DEADLINE_TYPE, BadDeadline, Deadline, is_closed, parse_deadline
from decision_notes import DECISION_TYPES, Decision, decisions_among
from kbdd_client import KbddClient, KbddToolError, KbddUnavailable

# Longer than any title or path a person writes, and short enough that no single one fills the context.
MAX_TEXT = 200

# Control characters, invisible ones, and halves of a character, which cannot be printed.
_CONTROL = re.compile("[\x00-\x1f\x7f-\x9f\u200b\u200e\u200f\u2028-\u202e\u2060-\u2064\ufeff\ud800-\udfff]")

# Every line of the hook begins with `sodan:`.
_OWN_VOICE = re.compile(r"\bsodan[^\w\s]*\s*[:：]", re.I)


@dataclass(frozen=True)
class Project:
    """What the user files bases under in kbdd. A base that is filed nowhere is a project of its own."""

    name: str
    category: str | None


@dataclass(frozen=True)
class Fault:
    place: str  # a base, or a note in it
    reason: str


@dataclass
class Overview:
    projects: dict[str, Project] = field(default_factory=dict)  # by the name of the base
    decisions: list[Decision] = field(default_factory=list)
    deadlines: list[Deadline] = field(default_factory=list)
    faults: list[Fault] = field(default_factory=list)
    home: str | None = None  # the base around the folder of the session


def read_overview(*, kbdd: KbddClient, folder: Path | None = None) -> Overview:
    """Raises when kbdd cannot name the bases. After that every failure is a fault of one base."""
    bases = kbdd.call("bases")["bases"]
    overview = Overview(home=find_home(bases=bases, folder=folder) if folder else None)

    for base in bases:
        name = base["name"]
        category = base.get("category")
        overview.projects[name] = Project(name=to_line(base.get("project") or name), category=to_line(category) if category else None)

        try:
            _read_base(kbdd=kbdd, name=name, overview=overview)
        except (KbddToolError, KbddUnavailable) as error:
            overview.faults.append(Fault(place=name, reason=to_line(error)))
        except Exception as error:  # an answer in a shape nobody expected must not cost the other bases
            overview.faults.append(Fault(place=name, reason=f"kbdd's answer makes no sense: {to_line(repr(error))}"))

    return overview


def find_home(*, bases: list[dict], folder: Path) -> str | None:
    """The innermost base around the folder."""
    here = folder.resolve()
    roots = {base["name"]: Path(base["root"]).resolve() for base in bases}
    around = [name for name, root in roots.items() if root == here or root in here.parents]

    return max(around, key=lambda name: len(roots[name].parts), default=None)


def to_line(text: object, *, max_length: int = MAX_TEXT) -> str:
    """The text on one line, without control characters and without a word that passes for sodan's own, cut at `max_length`."""
    line = " ".join(_CONTROL.sub(" ", str(text)).split())
    line = _OWN_VOICE.sub("sodan -", line)

    return line if len(line) <= max_length else line[: max_length - 1] + "…"


def quote(text: str) -> str:
    """A text of a note as the session sees it: in quotes, so its end is plain and it reads as data."""
    return '"' + text.replace('"', "'") + '"'


def _read_base(*, kbdd: KbddClient, name: str, overview: Overview) -> None:
    types = {t["id"] if isinstance(t, dict) else t for t in kbdd.call("vocabulary", base=name).get("types", [])}

    # Some bases hold thousands of notes and neither a decision nor a deadline: their notes are not asked for.
    if not types & (DECISION_TYPES | {DEADLINE_TYPE}):
        return

    notes = kbdd.call("notes", base=name)["notes"]

    # The deadlines first: they are what must not be lost when something else in the base is wrong.
    for note in notes:
        if note.get("type") == DEADLINE_TYPE and not is_closed(note.get("status")):
            _read_deadline(kbdd=kbdd, name=name, note=note, overview=overview)
        elif DEADLINE_TYPE in types and _is_misfiled(note):
            reason = f"it lies among the deadlines and has the type {to_line(note.get('type'))}, so its day is not looked at"
            overview.faults.append(Fault(place=f"{name}: {to_line(note['path'])}", reason=reason))

    decisions = decisions_among(notes=notes, base=name)
    overview.decisions += [replace(d, title=to_line(d.title), path=to_line(d.path)) for d in decisions]


def _is_misfiled(note: dict) -> bool:
    """Without `type: deadline` a note gets the default type of its base, and kbdd finds nothing wrong with it."""
    folders = note["path"].split("/")[:-1]

    return "deadlines" in folders and note.get("type") != DEADLINE_TYPE and not note["path"].endswith("README.md")


def _read_deadline(*, kbdd: KbddClient, name: str, note: dict, overview: Overview) -> None:
    path = note["path"]
    place = f"{name}: {to_line(path)}"

    try:
        text = kbdd.call("note", base=name, path=path)["text"]
        parsed = parse_deadline(text=text, base=name, title=to_line(note.get("title") or path), path=to_line(path))
    except (BadDeadline, KbddToolError) as error:
        overview.faults.append(Fault(place=place, reason=to_line(error)))
        return

    overview.deadlines.append(parsed.deadline)
    overview.faults += [Fault(place=place, reason=reason) for reason in parsed.faults]
