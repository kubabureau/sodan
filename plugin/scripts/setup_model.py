"""The words of sodan's setup: a step, the change it would make, the context it runs in, and the user's answers.

They live apart from setup.py, which lists the steps and runs them, so each step's module can use them without importing setup.py.
setup.py gives the same names again, so `setup.Change` and `setup_model.Change` are one class.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from setup_machine import Machine


@dataclass
class Change:
    """What one step would change: a line for the plan, and the details the user may want before saying yes."""

    step: str
    summary: str
    details: list[str] = field(default_factory=list)


class StepFailed(Exception):
    """A step could not do its work. The message is for the user: what failed and what to do next."""


@dataclass
class Answers:
    """What only the user decides, asked by the setup skill; the defaults are the plan's."""

    starter_folder: Path
    starter_name: str = "me"
    language: str = "en"
    words: Path | None = None  # a JSON file with the starter base's headings and README in a language sodan has no words for


@dataclass
class Context:
    """What every step gets: the machine, the plugin's folder, the answers, and what earlier steps learned for later ones."""

    machine: Machine
    plugin: Path
    answers: Answers
    kbdd: list[str] | None = None  # the argv that runs kbdd, once a step found one at any version
    kbdd_env: dict[str, str] = field(default_factory=dict)  # what kbdd's argv needs in the environment, such as a PATH with its node
    # An older kbdd than the pin still reads the bases, so the plan speaks of the user's real registry; it never changes anything.
    kbdd_outdated: bool = False

    def run_kbdd(self, args: list[str], timeout: float = 120) -> subprocess.CompletedProcess:
        """Run kbdd to change or check a base: only a kbdd at the pin, which the kbdd step installed or found."""
        if self.kbdd is None:
            raise StepFailed("kbdd is not installed yet; run setup again from the start.")
        if self.kbdd_outdated:
            raise StepFailed("kbdd is older than sodan needs and was not updated; run setup again from the start.")
        return self.machine.run([*self.kbdd, *args], env=self.kbdd_env or None, timeout=timeout)


class Step(Protocol):
    """One thing setup makes true. `check` changes nothing and says what `apply` would do, or None when it is already true."""

    name: str

    def check(self, ctx: Context) -> Change | None: ...

    def apply(self, ctx: Context) -> None: ...
