"""What a deadline note says, and how loud it is on a given day. It reads the text of a note and knows neither kbdd nor the clock.

A deadline is a note of type `deadline`: `due` is its day, `warn_days` how long before to begin, `quiet_until` a day before which
the user wants no word. What cannot be read is told with the field at fault, because a deadline passed over without a word is
what sodan is there to prevent.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import enum
import re
from dataclasses import dataclass
from datetime import date, timedelta

DEADLINE_TYPE = "deadline"
# Any other status counts as open: a word that sodan does not know must not silence a deadline.
CLOSED_STATUSES = {"done", "superseded", "resolved"}

DEFAULT_WARN_DAYS = 30
# From here on there may be one working week left to act.
FIRST_DAYS = 7

# An earlier year is a slip of the hand, and the days before the first year of the calendar cannot be counted.
FIRST_YEAR = 2000

_FRONT_MATTER = re.compile(r"\ufeff?---\r?\n(.*?)\r?\n---", re.S)
# `key: value`, with the value in quotes or bare, and a comment after it.
_FIELD = re.compile(r"""^["']?(?P<key>[\w-]+)["']?[ \t]*:[ \t]*(?:"(?P<double>[^"]*)"|'(?P<single>[^']*)'|(?P<bare>[^#\r\n]*))""", re.M)


class BadDeadline(Exception):
    """A field that cannot be read; the message names it and says how to write it."""


class Loudness(enum.Enum):
    SILENT = "silent"
    LINE = "line"
    FIRST = "first"


@dataclass(frozen=True)
class Deadline:
    due: date
    warn_days: int
    quiet_until: date | None
    base: str
    title: str
    path: str

    @property
    def key(self) -> str:
        return f"{self.base}: {self.path}"


@dataclass(frozen=True)
class ParsedDeadline:
    deadline: Deadline
    faults: tuple[str, ...]  # what is wrong with the optional fields, which stand at their defaults


def is_closed(status: str | None) -> bool:
    return (status or "").lower() in CLOSED_STATUSES


def parse_deadline(*, text: str, base: str, title: str, path: str) -> ParsedDeadline:
    """Raises BadDeadline without a readable `due`. A bad optional field is a fault beside the deadline and hides no day."""
    fields = _read_front_matter(text)
    due = _read_day(fields=fields, name="due")

    if due is None:
        raise BadDeadline("`due` must be a day such as 2027-03-04")

    faults = []
    warn_days, quiet_until = DEFAULT_WARN_DAYS, None

    try:
        warn_days = _read_warn_days(fields)
    except BadDeadline as error:
        faults.append(str(error))

    try:
        quiet_until = _read_day(fields=fields, name="quiet_until")
    except BadDeadline as error:
        faults.append(str(error))

    deadline = Deadline(due=due, warn_days=warn_days, quiet_until=quiet_until, base=base, title=title, path=path)

    # A key such as `warn` would be passed over, and the deadline told too late.
    known = {_simplify(name) for name in ("warn_days", "quiet_until")}
    faults += [f"`{key}` is no field; write `warn_days` or `quiet_until`" for key in fields if key.startswith(("warn", "quiet")) and key not in known]

    return ParsedDeadline(deadline=deadline, faults=tuple(faults))


def find_loudness(*, deadline: Deadline, today: date) -> Loudness:
    if deadline.quiet_until and today < deadline.quiet_until:
        return Loudness.SILENT

    if today < deadline.due - timedelta(days=deadline.warn_days):
        return Loudness.SILENT

    days_left = (deadline.due - today).days

    return Loudness.FIRST if days_left <= FIRST_DAYS else Loudness.LINE


def _read_front_matter(text: str) -> dict[str, str]:
    """The fields by their plain names: `warn-days` and `warnDays` are `warndays`, so a slip in a key does not lose its value."""
    found = _FRONT_MATTER.match(text)

    if not found:
        return {}

    return {_simplify(field["key"]): _read_value(field) for field in _FIELD.finditer(found.group(1))}


def _simplify(name: str) -> str:
    return re.sub(r"[_-]", "", name).lower()


def _read_value(field: re.Match) -> str:
    value = (field["double"] or field["single"] or field["bare"] or "").strip()

    # Two ways to write "nothing" in YAML.
    return "" if value in {"~", "null"} else value


def _read_day(*, fields: dict[str, str], name: str) -> date | None:
    """The day, or None when the field is empty or not there."""
    value = fields.get(_simplify(name))

    if not value:
        return None

    try:
        day = date.fromisoformat(value)
    except ValueError:
        day = None

    if day is None or day.year < FIRST_YEAR:
        raise BadDeadline(f"`{name}` must be a day such as 2027-03-04")

    return day


def _read_warn_days(fields: dict[str, str]) -> int:
    value = fields.get(_simplify("warn_days"))

    if not value:
        return DEFAULT_WARN_DAYS

    if not re.fullmatch(r"[0-9]{1,4}", value):
        raise BadDeadline("`warn_days` must be a whole number of days such as 30")

    return int(value)
