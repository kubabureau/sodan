"""setup.py's plan and apply, with two toy steps: only pending steps are planned, apply re-checks each step and stops at the first failure."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

import setup
from setup_model import Change, Context, StepFailed

from .fake_machine import FakeMachine


@dataclass
class Toy:
    """A step that is pending until applied; `fails` makes its apply fail, `pending_at_apply` changes what apply's re-check sees."""

    name: str
    pending: bool = True
    fails: bool = False
    pending_at_apply: bool | None = None
    applied: list[str] = field(default_factory=list)
    checks: int = 0

    def check(self, ctx: Context) -> Change | None:
        self.checks += 1
        if self.checks > 1 and self.pending_at_apply is not None:
            self.pending = self.pending_at_apply
        return Change(self.name, f"do {self.name}", [f"{self.name} detail"]) if self.pending else None

    def apply(self, ctx: Context) -> None:
        if self.fails:
            raise StepFailed(f"{self.name} broke; run setup again")
        self.applied.append(self.name)
        self.pending = False


def run(tmp_path, capsys, steps, *argv):
    code = setup.main(list(argv), machine=FakeMachine(tmp_path), steps=steps)
    return code, capsys.readouterr().out


def test_plan_lists_only_pending_steps(tmp_path, capsys):
    code, out = run(tmp_path, capsys, [Toy("one", pending=False), Toy("two")], "plan")
    assert code == 0
    assert "do two" in out and "two detail" in out
    assert "do one" not in out


def test_plan_json_shape(tmp_path, capsys):
    code, out = run(tmp_path, capsys, [Toy("one", pending=False), Toy("two")], "plan", "--json")
    assert code == 0
    assert json.loads(out) == [{"step": "two", "summary": "do two", "details": ["two detail"]}]


def test_apply_rechecks_and_stops_at_first_failure(tmp_path, capsys):
    gone = Toy("gone", pending_at_apply=False)  # pending at plan time, done by the time apply re-checks it
    gone.checks = 1
    good, bad, after = Toy("good"), Toy("bad", fails=True), Toy("after")
    code, out = run(tmp_path, capsys, [gone, good, bad, after], "apply")
    assert code == 1
    assert gone.applied == [] and good.applied == ["good"] and after.applied == [] and after.checks == 0
    assert "bad broke; run setup again" in out
    assert len(out.strip().splitlines()) == 3  # one line per step reached


def test_done_machine_prints_set_up(tmp_path, capsys):
    code, out = run(tmp_path, capsys, [Toy("one", pending=False)], "plan")
    assert (code, out.strip()) == (0, "Sodan is set up")
    code, out = run(tmp_path, capsys, [Toy("one", pending=False)], "plan", "--json")
    assert json.loads(out) == []


def answers_seen(tmp_path, capsys, *argv):
    seen = {}

    class Spy(Toy):
        def check(self, ctx):
            seen["answers"] = ctx.answers
            return None

    run(tmp_path, capsys, [Spy("spy")], "plan", *argv)
    return seen["answers"]


def test_answers_default_to_the_starter_folder_in_documents(tmp_path, capsys):
    (tmp_path / "Documents").mkdir()  # every Mac has it, and most Linux desktops
    answers = answers_seen(tmp_path, capsys, "--language", "ru")
    assert answers.starter_folder == tmp_path / "Documents" / "Sodan" / "me"
    assert (answers.starter_name, answers.language, answers.words) == ("me", "ru", None)


def test_a_home_without_documents_gets_the_starter_folder_in_the_home(tmp_path, capsys):
    # A Linux server has no ~/Documents, and a desktop in another language names it otherwise; setup does not make one.
    assert answers_seen(tmp_path, capsys).starter_folder == tmp_path / "Sodan" / "me"
    (tmp_path / "Documents").write_text("a file of that name is no folder for notes")
    assert answers_seen(tmp_path, capsys).starter_folder == tmp_path / "Sodan" / "me"
    assert (tmp_path / "Documents").is_file() and not (tmp_path / "Sodan").exists()  # the plan made nothing


def test_the_default_folder_ends_in_the_bases_name_and_a_given_folder_wins(tmp_path, capsys):
    assert answers_seen(tmp_path, capsys, "--name", "work").starter_folder == tmp_path / "Sodan" / "work"
    given = answers_seen(tmp_path, capsys, "--name", "work", "--starter-folder", str(tmp_path / "notes"))
    assert given.starter_folder == tmp_path / "notes"


def test_a_check_that_fails_stops_the_plan_with_its_message(tmp_path, capsys):
    class Broken(Toy):
        def check(self, ctx):
            raise StepFailed("cannot read")

    code, out = run(tmp_path, capsys, [Broken("broken")], "plan")
    assert code == 1 and "broken" in out and "cannot read" in out


def test_steps_run_in_the_plans_order():
    # The bases need kbdd; the starter base comes after Sodan's, because its declaration names `sodan` as a neighbour.
    assert [step.name for step in setup.STEPS] == ["prerequisites", "node", "kbdd", "system-base", "starter-base", "managed-block"]
