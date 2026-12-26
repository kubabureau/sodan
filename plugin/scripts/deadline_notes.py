"""What a deadline note says, and how loud it is on a given day. It reads the text of a note and knows neither kbdd nor the clock.

A deadline is a note of type `deadline`: `due` is its day, `warn_days` how long before to begin, `quiet_until` a day before which
the user wants no word. A note that cannot be read is an error with the field at fault, because a deadline passed over without
a word is what sodan is there to prevent.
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

_FRONT_MATTER = re.compile(r"---\r?\n(.*?)\r?\n---", re.S)
# `key: value`, with the value in quotes or bare, and a comment after it.
_FIELD = re.compile(r"""^(?P<key>\w+):[ \t]*(?:"(?P<double>[^"]*)"|'(?P<single>[^']*)'|(?P<bare>[^#\r\n]*))""", re.M)


class BadDeadline(Exception):
    """A deadline note whose fields cannot be read; the message names the field and says how to write it."""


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


def is_closed(status: str | None) -> bool:
    return status in CLOSED_STATUSES


def parse_deadline(*, text: str, base: str, title: str, path: str) -> Deadline:
    fields = _read_front_matter(text)
    due = _read_day(fields=fields, name="due")

    if due is None:
        raise BadDeadline("`due` must be a day such as 2027-03-04")

    return Deadline(
        due=due,
        warn_days=_read_warn_days(fields),
        quiet_until=_read_day(fields=fields, name="quiet_until"),
        base=base,
        title=title,
        path=path,
    )


def find_loudness(*, deadline: Deadline, today: date) -> Loudness:
    if deadline.quiet_until and today < deadline.quiet_until:
        return Loudness.SILENT

    if today < deadline.due - timedelta(days=deadline.warn_days):
        return Loudness.SILENT

    days_left = (deadline.due - today).days

    return Loudness.FIRST if days_left <= FIRST_DAYS else Loudness.LINE


def _read_front_matter(text: str) -> dict[str, str]:
    found = _FRONT_MATTER.match(text)

    if not found:
        return {}

    return {field["key"]: (field["double"] or field["single"] or field["bare"] or "").strip() for field in _FIELD.finditer(found.group(1))}


def _read_day(*, fields: dict[str, str], name: str) -> date | None:
    """The day, or None when the field is empty or not there."""
    value = fields.get(name)

    if not value:
        return None

    try:
        return date.fromisoformat(value)
    except ValueError:
        raise BadDeadline(f"`{name}` must be a day such as 2027-03-04") from None


def _read_warn_days(fields: dict[str, str]) -> int:
    value = fields.get("warn_days")

    if not value:
        return DEFAULT_WARN_DAYS

    if not re.fullmatch(r"[0-9]{1,4}", value):
        raise BadDeadline("`warn_days` must be a whole number of days such as 30")

    return int(value)
