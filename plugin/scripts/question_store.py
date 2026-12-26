"""The questions that Claude asked the user in the morning, in one file of sodan's folder: `questions.json`.

A closed question stays in the file, so it is not asked again. It knows neither Claude nor the clock.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import json
from dataclasses import asdict, dataclass, replace
from datetime import date, timedelta
from pathlib import Path

import sodan_state as state

FILE = "questions.json"

OPEN = "open"
# `answered`: the user said something. `dropped`: this one question is not worth an answer. `never`: nor is its subject.
CLOSED_STATUSES = ("answered", "dropped", "never")

# A question is about the work of a day or two; after a week its moment is over, and it must not keep a new one out.
DAYS_OPEN = 7


class DamagedStore(Exception):
    """The file is there and cannot be read. It is left as it is, because it holds what the user never wants to be asked."""


@dataclass(frozen=True)
class Question:
    number: int
    asked_on: date
    text: str
    reason: str
    status: str

    @property
    def key(self) -> str:
        return f"question {self.number}"


def read_questions(folder: Path) -> list[Question]:
    path = folder / FILE

    if not path.exists():
        return []

    try:
        entries = json.loads(path.read_text(encoding="utf-8"))

        return [Question(**{**entry, "asked_on": date.fromisoformat(entry["asked_on"])}) for entry in entries]
    except (ValueError, TypeError, KeyError) as error:
        raise DamagedStore(f"{path} cannot be read ({error}); mend it or move it away") from error


def find_open(*, questions: list[Question], today: date) -> list[Question]:
    first_day = today - timedelta(days=DAYS_OPEN - 1)

    return [question for question in questions if question.status == OPEN and question.asked_on >= first_day]


def add_questions(*, folder: Path, drafts: list[tuple[str, str]], today: date) -> None:
    """Each draft is the question and the reason why Claude asks it."""
    questions = read_questions(folder)
    first = max((question.number for question in questions), default=0) + 1

    for number, (text, reason) in enumerate(drafts, first):
        questions.append(Question(number=number, asked_on=today, text=text, reason=reason, status=OPEN))

    _write_questions(folder=folder, questions=questions)


def close_question(*, folder: Path, number: int, status: str) -> None:
    questions = read_questions(folder)

    if number not in {question.number for question in questions}:
        raise KeyError(number)

    closed = [replace(question, status=status) if question.number == number else question for question in questions]
    _write_questions(folder=folder, questions=closed)


def _write_questions(*, folder: Path, questions: list[Question]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    entries = [{**asdict(question), "asked_on": question.asked_on.isoformat()} for question in questions]
    state.write_atomically(folder / FILE, json.dumps(entries, ensure_ascii=False, indent=1) + "\n")
