"""Setup's two base steps: sodan's system base copied and connected read-only, and the user's starter base made only when needed.

Most tests run against the fake machine with a small fake of kbdd's registry; the last one runs the real kbdd with a temporary KBDD_HOME.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from setup_bases import StarterBase, SystemBase
from setup_machine import Machine
from setup_model import Answers, Context, StepFailed

from .fake_machine import FakeMachine, done

PLUGIN = Path(__file__).resolve().parents[3] / "plugin"
DECISIONS = {"types": [{"id": "decision", "label": "Decisions"}], "required": []}
NO_DECISIONS = {"types": [{"id": "rule", "label": "Rules"}], "required": []}


class FakeKbdd:
    """kbdd's registry on the fake machine: the MCP tool `bases`, and connect, disconnect, build and check, with what each run did."""

    def __init__(self, machine: FakeMachine) -> None:
        self.machine = machine
        self.bases: dict[str, tuple[str, bool]] = {}  # name -> (root, read-only)
        self.fail: dict[str, str] = {}  # kbdd subcommand -> the message it fails with
        machine.on(["kbdd"], self.answer)
        machine.bases = lambda: [{"name": n, "root": r, "read_only": ro} for n, (r, ro) in self.bases.items()]

    def answer(self, args: list, env: dict) -> subprocess.CompletedProcess:
        command, rest = args[1], args[2:]
        if command in self.fail:
            return done(args, 2, stderr=self.fail[command])
        if command == "connect":
            name = rest[rest.index("--as") + 1]
            if name in self.bases:
                return done(args, 2, stderr=f"'{name}' is already declared")
            self.bases[name] = (str(Path(rest[0]).resolve()), "--read-only" in rest)
        if command == "disconnect":
            self.bases.pop(rest[0])
        return done(args)

    def commands(self) -> list[list[str]]:
        return [args[1:] for args, _ in self.machine.runs if args[0] == "kbdd"]


@pytest.fixture
def plugin(tmp_path):
    folder = tmp_path / "plugin"
    shutil.copytree(PLUGIN / "base", folder / "base")
    shutil.copytree(PLUGIN / "starter", folder / "starter")
    return folder


@pytest.fixture
def machine(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    fake = FakeMachine(home)
    fake.on(["git"], done())
    return fake


@pytest.fixture
def kbdd(machine):
    return FakeKbdd(machine)


def context(machine, plugin, kbdd_found=True, **answers) -> Context:
    folder = answers.pop("folder", machine.home / "Documents" / "Sodan" / "me")
    ctx = Context(machine, plugin, Answers(folder, **answers))
    if kbdd_found:
        ctx.kbdd = ["kbdd"]
    return ctx


def copy_of(machine) -> Path:
    return machine.home / ".sodan" / "base"


# The system base


def test_system_base_is_copied_connected_read_only_and_checked(machine, plugin, kbdd):
    ctx = context(machine, plugin)
    change = SystemBase().check(ctx)
    assert "~/.sodan/base" in change.summary and "read-only" in change.summary
    SystemBase().apply(ctx)
    assert (copy_of(machine) / "rules" / "session.md").read_bytes() == (plugin / "base" / "rules" / "session.md").read_bytes()
    assert kbdd.bases["sodan"] == (str(copy_of(machine).resolve()), True)
    assert kbdd.commands()[-1] == ["check", "sodan"]
    assert SystemBase().check(ctx) is None


def test_the_session_files_beside_the_base_stay(machine, plugin, kbdd):
    """The hooks keep the session files in ~/.sodan too, and make the folder before setup ever ran."""
    decisions = copy_of(machine).parent / "sessions" / "S" / "decisions.jsonl"
    decisions.parent.mkdir(parents=True)
    decisions.write_text("{}\n")
    ctx = context(machine, plugin)
    SystemBase().apply(ctx)
    assert (copy_of(machine) / "README.md").exists()
    assert decisions.read_text() == "{}\n"


def test_system_base_copy_is_refreshed_when_the_plugin_changes(machine, plugin, kbdd):
    ctx = context(machine, plugin)
    SystemBase().apply(ctx)
    (plugin / "base" / "rules" / "notes.md").write_text("a new rule\n")
    (plugin / "base" / "rules" / "style.md").write_text("another rule\n")
    change = SystemBase().check(ctx)
    assert "Refresh" in change.summary
    assert any("rules/notes.md" in d for d in change.details) and any("rules/style.md" in d for d in change.details)
    SystemBase().apply(ctx)
    assert (copy_of(machine) / "rules" / "notes.md").read_text() == "a new rule\n"
    assert (copy_of(machine) / "rules" / "style.md").exists()
    assert SystemBase().check(ctx) is None


def test_user_edit_in_the_copy_is_replaced_and_said_in_the_plan(machine, plugin, kbdd):
    ctx = context(machine, plugin)
    SystemBase().apply(ctx)
    (copy_of(machine) / "rules" / "session.md").write_text("my edit\n")
    (copy_of(machine) / "mine.md").write_text("my own note\n")
    change = SystemBase().check(ctx)
    said = "\n".join(change.details)
    assert "rules/session.md" in said and "mine.md" in said
    assert "lost" in said  # the user learns, before the "yes", that an edit in the copy does not survive
    SystemBase().apply(ctx)
    assert (copy_of(machine) / "rules" / "session.md").read_bytes() == (plugin / "base" / "rules" / "session.md").read_bytes()
    assert not (copy_of(machine) / "mine.md").exists()


def test_build_output_and_finder_files_do_not_count_as_a_difference(machine, plugin, kbdd):
    ctx = context(machine, plugin)
    SystemBase().apply(ctx)
    (copy_of(machine) / ".kbdd" / "kb.html").write_text("<html>")
    (copy_of(machine) / "rules" / ".DS_Store").write_bytes(b"\0")
    assert SystemBase().check(ctx) is None


def test_sodan_connected_read_write_at_the_copy_is_reconnected_read_only(machine, plugin, kbdd):
    ctx = context(machine, plugin)
    SystemBase().apply(ctx)
    kbdd.bases["sodan"] = (kbdd.bases["sodan"][0], False)
    change = SystemBase().check(ctx)
    assert "read-only" in change.summary
    SystemBase().apply(ctx)
    assert kbdd.bases["sodan"][1] is True
    assert ["disconnect", "sodan"] in kbdd.commands()


def test_sodan_connected_from_another_folder_is_refused_and_left_alone(machine, plugin, kbdd, tmp_path):
    kbdd.bases["sodan"] = (str(tmp_path / "authors-checkout"), False)
    ctx = context(machine, plugin)
    change = SystemBase().check(ctx)
    assert str(tmp_path / "authors-checkout") in change.summary
    assert any("kbdd disconnect sodan" in d for d in change.details)
    with pytest.raises(StepFailed, match="authors-checkout"):
        SystemBase().apply(ctx)
    assert kbdd.commands() == []  # neither disconnected nor touched
    assert not copy_of(machine).exists()


def test_a_red_check_of_the_system_base_fails_the_step(machine, plugin, kbdd):
    kbdd.fail["check"] = "rules/notes.md: a link leads nowhere"
    with pytest.raises(StepFailed, match="leads nowhere"):
        SystemBase().apply(context(machine, plugin))


def test_a_plan_before_kbdd_is_installed_lists_both_bases_and_runs_no_kbdd(machine, plugin):
    ctx = context(machine, plugin, kbdd_found=False)
    assert SystemBase().check(ctx) is not None
    assert StarterBase().check(ctx) is not None
    assert machine.runs == [] and machine.mcp_opens == []


def test_an_older_kbdd_still_reads_what_is_connected_for_the_plan(machine, plugin, kbdd, tmp_path):
    # kbdd before 0.5.0 has no `kbdd bases --json` and no read-only mode; its MCP tool `bases` answers, without `read_only`.
    machine.bases = lambda: [{"name": "work", "root": str(tmp_path / "work")}, {"name": "sodan", "root": str(tmp_path / "checkout")}]
    machine.vocabularies["work"] = DECISIONS
    ctx = context(machine, plugin)
    ctx.kbdd_outdated = True  # the kbdd step found it, older than the pin, and plans its update
    assert StarterBase().check(ctx) is None  # the user's own base for decisions, not "Make your own base"
    assert str(tmp_path / "checkout") in SystemBase().check(ctx).summary  # a sodan from elsewhere is said before the "yes"
    assert machine.runs == []


def test_an_older_kbdd_is_never_run_to_change_anything(machine, plugin, kbdd):
    ctx = context(machine, plugin)
    ctx.kbdd_outdated = True
    with pytest.raises(StepFailed, match="older"):
        SystemBase().apply(ctx)
    assert kbdd.commands() == []


# The starter base


def test_starter_is_skipped_when_a_base_declares_decisions(machine, plugin, kbdd, tmp_path):
    kbdd.bases["work"] = (str(tmp_path / "work"), False)
    machine.vocabularies["work"] = DECISIONS
    assert StarterBase().check(context(machine, plugin)) is None


def test_a_read_only_base_with_decisions_is_no_place_for_the_users_own(machine, plugin, kbdd, tmp_path):
    kbdd.bases["team"] = (str(tmp_path / "team"), True)
    kbdd.bases["sodan"] = (str(tmp_path / "sodan"), True)
    machine.vocabularies.update(team=DECISIONS, sodan=NO_DECISIONS)
    assert StarterBase().check(context(machine, plugin)) is not None


def test_a_base_whose_folder_is_gone_does_not_stop_the_check(machine, plugin, kbdd, tmp_path):
    kbdd.bases["gone"] = (str(tmp_path / "gone"), False)  # no vocabulary: kbdd refuses it
    assert StarterBase().check(context(machine, plugin)) is not None


def test_starter_never_writes_into_a_non_empty_folder(machine, plugin, kbdd, tmp_path):
    folder = tmp_path / "taken"
    folder.mkdir()
    (folder / "notes.txt").write_text("mine\n")
    ctx = context(machine, plugin, folder=folder)
    change = StarterBase().check(ctx)
    assert any("not empty" in d for d in change.details)
    with pytest.raises(StepFailed, match="not empty"):
        StarterBase().apply(ctx)
    assert [p.name for p in folder.iterdir()] == ["notes.txt"]
    assert machine.runs == []  # kbdd was only asked, through its MCP, what is connected


def test_a_folder_holding_only_finders_file_counts_as_empty(machine, plugin, kbdd, tmp_path):
    folder = tmp_path / "made-in-finder"
    folder.mkdir()
    (folder / ".DS_Store").write_bytes(b"\0")
    ctx = context(machine, plugin, folder=folder)
    assert "cannot" not in StarterBase().check(ctx).summary
    StarterBase().apply(ctx)
    assert (folder / ".kbdd" / "data" / "base.yaml").exists()


def test_a_failure_in_a_finder_folder_leaves_finders_file(machine, plugin, kbdd, tmp_path):
    folder = tmp_path / "made-in-finder"
    folder.mkdir()
    (folder / ".DS_Store").write_bytes(b"\0")
    kbdd.fail["check"] = "decisions: a heading is missing"
    with pytest.raises(StepFailed):
        StarterBase().apply(context(machine, plugin, folder=folder))
    assert [p.name for p in folder.iterdir()] == [".DS_Store"]


def test_starter_is_made_committed_connected_and_checked(machine, plugin, kbdd):
    machine.on(["git", "-C"], lambda args, env: done(args, stdout="me@example.com\n" if "config" in args else ""))
    ctx = context(machine, plugin, language="ru")
    change = StarterBase().check(ctx)
    assert "~/Documents/Sodan/me" in change.summary
    StarterBase().apply(ctx)
    folder = machine.home / "Documents" / "Sodan" / "me"
    assert "language: ru" in (folder / ".kbdd" / "data" / "base.yaml").read_text()
    steps = [args for args, _ in machine.runs]
    git = ["git", "-C", str(folder)]
    assert steps == [
        [*git, "init", "-q"],
        [*git, "add", "-A", "--", ".", ":(exclude).DS_Store"],  # no `kbdd build`: the template has nothing to build, and `kbdd check` below proves it
        [*git, "config", "user.email"],
        [*git, "commit", "-q", "-m", "sodan: the starter base"],
        ["kbdd", "connect", str(folder), "--as", "me"],
        ["kbdd", "check", "me"],
    ]
    machine.vocabularies["me"] = DECISIONS
    assert StarterBase().check(ctx) is None


@pytest.mark.parametrize("email", ["", "me@example.com"])
def test_the_commit_has_a_fallback_author_only_when_git_has_no_email(machine, plugin, kbdd, email):
    machine.on(["git", "-C"], lambda args, env: done(args, 0 if email or "config" not in args else 1, stdout=email))
    StarterBase().apply(context(machine, plugin))
    commit = next(args for args, _ in machine.runs if "commit" in args)
    assert ("user.email=sodan@localhost" in commit) is (email == "")


def test_a_taken_name_is_said_in_the_plan(machine, plugin, kbdd, tmp_path):
    kbdd.bases["me"] = (str(tmp_path / "me"), False)
    machine.vocabularies["me"] = NO_DECISIONS
    change = StarterBase().check(context(machine, plugin))
    assert any("me" in d and "already" in d for d in change.details)


def test_a_language_without_words_is_said_in_the_plan_and_words_make_it(machine, plugin, kbdd, tmp_path):
    change = StarterBase().check(context(machine, plugin, language="de"))
    assert any("de" in d for d in change.details) and "cannot" in change.summary
    words = json.loads((plugin / "starter" / "languages" / "en.json").read_text())
    path = tmp_path / "de.json"
    path.write_text(json.dumps(words))
    ctx = context(machine, plugin, language="de", words=path)
    assert "cannot" not in StarterBase().check(ctx).summary
    StarterBase().apply(ctx)


def test_a_failure_after_the_folder_is_made_leaves_nothing_behind(machine, plugin, kbdd, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    kbdd.fail["check"] = "decisions: a heading is missing"
    for folder in (empty, tmp_path / "absent"):
        with pytest.raises(StepFailed, match="heading is missing"):
            StarterBase().apply(context(machine, plugin, folder=folder))
        assert "me" not in kbdd.bases
    assert list(empty.iterdir()) == [] and not (tmp_path / "absent").exists()


def test_a_git_that_does_not_run_names_no_one_systems_installer(machine, plugin, kbdd):
    def gone(args, env):
        raise FileNotFoundError("git")

    machine.on(["git"], gone)
    with pytest.raises(StepFailed, match="git did not run") as failure:
        StarterBase().apply(context(machine, plugin))
    said = str(failure.value)
    assert "Command Line Tools" not in said  # a Mac's way to git; setup's first step says each system's own
    assert "setup's first step says how to install it" in said and said.endswith("run setup again.")
    assert not (machine.home / "Documents" / "Sodan" / "me").exists()


# The real kbdd


def kbdd_json(*args):
    return json.loads(subprocess.run(["kbdd", *args], capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(shutil.which("kbdd") is None, reason="kbdd is not on PATH")
def test_both_steps_on_an_empty_home_with_the_real_kbdd(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    ctx = Context(Machine(home), PLUGIN, Answers(home / "Documents" / "Sodan" / "me", "me", "ru"))
    ctx.kbdd = ["kbdd"]
    for step in (SystemBase(), StarterBase()):
        step.apply(ctx)
    assert SystemBase().check(ctx) is None and StarterBase().check(ctx) is None
    bases = {b["name"]: b for b in kbdd_json("bases", "--json")["bases"]}
    assert bases["sodan"]["read_only"] is True and bases["me"]["read_only"] is False
    for name in ("sodan", "me"):
        assert subprocess.run(["kbdd", "check", name], capture_output=True).returncode == 0
