"""The questions that Claude asked the user in the morning, in one file of sodan's folder: `questions.json`.

A closed question stays in the file, so it is not asked again. Beside the questions stands the day Claude was last asked, also when
it had nothing to ask. Every change happens under a lock, because a session may close a question while the morning adds one. It
knows neither Claude nor the clock.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import fcntl
import json
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field, replace
from datetime import date, timedelta
from pathlib import Path

import sodan_state as state

FILE = "questions.json"
LOCK = "questions.lock"

OPEN = "open"
# `answered`: the user said something. `dropped`: this one question is not worth an answer. `never`: nor is its subject.
NEVER = "never"
CLOSED_STATUSES = ("answered", "dropped", NEVER)

MAX_WAITING = 3

# A question is about the work of a day or two; after a week its moment is over, and it must not keep a new one out.
DAYS_OPEN = 7


class DamagedStore(Exception):
    """The file is there and cannot be read. It is left as it is, because it holds what the user never wants to be asked."""


class UnknownQuestion(Exception):
    """No question has this number."""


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


@dataclass
class Store:
    questions: list[Question] = field(default_factory=list)
    last_asked: date | None = None


def read_store(folder: Path) -> Store:
    path = folder / FILE

    if not path.exists():
        return Store()

    try:
        content = json.loads(path.read_text(encoding="utf-8"))
        questions = [Question(**{**entry, "asked_on": date.fromisoformat(entry["asked_on"])}) for entry in content["questions"]]
        last_asked = content["last_asked"]

        return Store(questions=questions, last_asked=date.fromisoformat(last_asked) if last_asked else None)
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise DamagedStore(f"{path} cannot be read ({error}); mend it or move it away") from error


def find_open(*, questions: list[Question], today: date) -> list[Question]:
    first_day = today - timedelta(days=DAYS_OPEN - 1)

    return [question for question in questions if question.status == OPEN and question.asked_on >= first_day]


def find_room(*, content: Store, today: date) -> int:
    """How many questions may be added: none when Claude was asked today already."""
    if content.last_asked == today:
        return 0

    return max(0, MAX_WAITING - len(find_open(questions=content.questions, today=today)))


def add_questions(*, folder: Path, drafts: list[tuple[str, str]], today: date) -> int:
    """Keeps as many as there is room for, and the day. Each draft is a question and the reason why Claude asks it."""
    with _locked(folder):
        content = read_store(folder)
        kept = drafts[: find_room(content=content, today=today)]
        first = max((question.number for question in content.questions), default=0) + 1

        for number, (text, reason) in enumerate(kept, first):
            content.questions.append(Question(number=number, asked_on=today, text=text, reason=reason, status=OPEN))

        content.last_asked = today
        _write_store(folder=folder, content=content)

    return len(kept)


def close_question(*, folder: Path, number: int, status: str) -> None:
    """A subject that the user never wants stays closed, whatever is said of the question later."""
    with _locked(folder):
        content = read_store(folder)

        if number not in {question.number for question in content.questions}:
            raise UnknownQuestion(number)

        content.questions = [
            replace(question, status=status) if question.number == number and question.status != NEVER else question for question in content.questions
        ]
        _write_store(folder=folder, content=content)


@contextmanager
def _locked(folder: Path):
    folder.mkdir(parents=True, exist_ok=True)

    with open(folder / LOCK, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)  # let go when the file closes
        yield


def _write_store(*, folder: Path, content: Store) -> None:
    entries = [{**asdict(question), "asked_on": question.asked_on.isoformat()} for question in content.questions]
    written = {"last_asked": content.last_asked.isoformat() if content.last_asked else None, "questions": entries}
    state.write_atomically(folder / FILE, json.dumps(written, ensure_ascii=False, indent=1) + "\n")
