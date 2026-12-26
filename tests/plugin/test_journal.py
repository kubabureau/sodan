"""The journal script: the list of decisions of the last weeks over all bases, the waiting line, and one base's titles.

kbdd is the fake `kbdd mcp` (fixtures/fake_kbdd.py) put first on PATH; git and gh are a fake runner passed in, so no test needs them.
"""

import json
import os
import stat
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
import sodan_state as state
from journal import main

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
FAKE = Path(__file__).parent / "fixtures" / "fake_kbdd.py"
TODAY = date(2026, 12, 10)


def day(days_ago: int) -> str:
    return (TODAY - timedelta(days=days_ago)).isoformat()


def note(path: str, title: str, type_: str = "decision", status: str = "accepted") -> dict:
    return {"path": path, "type": type_, "status": status, "title": title}


@pytest.fixture
def kbdd(tmp_path, monkeypatch):
    """Three bases, every one of them listed by the journal, a client's too; returns their roots."""
    roots = {name: tmp_path / name for name in ("internal", "me", "client", "plain")}
    decisions = {"types": [{"id": "decision", "label": "Decisions"}]}
    data = {
        "bases": [{"name": n, "declares": n, "root": str(r)} for n, r in roots.items()],
        "vocabulary": {"internal": decisions, "me": {"types": ["adr"]}, "client": decisions, "plain": {"types": ["note"]}},
        "notes": {
            "internal": [
                note(f"d/{day(0)}-today.md", "Today"),
                note(f"d/{day(13)}-thirteen.md", "Thirteen days ago"),
                note(f"d/{day(14)}-fourteen.md", "Fourteen days ago"),
                note(f"d/{day(1)}-gone.md", "Superseded", status="superseded"),
                note("d/undated.md", "Undated"),
                note(f"f/{day(0)}-finding.md", "A finding", type_="note"),
            ],
            "me": [note(f"kb/{day(2)}-me.md", "In me", type_="adr"), note("kb/old.md", "Old in me", type_="adr")],
            "client": [note(f"d/{day(3)}-c.md", "The client's")],
            "plain": [note(f"{day(0)}-n.md", "never read", type_="decision")],
        },
    }
    data_file = tmp_path / "fake-kbdd.json"
    data_file.write_text(json.dumps(data))
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    exe = bin_dir / "kbdd"
    exe.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE}" "$@"\n')
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_KBDD_DATA", str(data_file))
    return roots


class FakeRunner:
    """Answers `git rev-parse --show-toplevel` and `gh pr list` the way the journal calls them; records the folders gh ran in."""

    def __init__(self, repos: dict[Path, list[str]], gh_fails: bool = False, local: tuple[Path, ...] = ()) -> None:
        self.repos = repos  # git root -> head branches of its open PRs
        self.gh_fails = gh_fails
        self.local = local  # repositories with no remote
        self.gh_in: list[Path] = []

    def __call__(self, cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
        if cmd[0] == "git" and cmd[3] == "remote":
            return subprocess.CompletedProcess(cmd, 0, stdout="" if Path(cmd[2]) in self.local else "8\n")
        if cmd[0] == "git":
            folder = Path(cmd[2])
            around = [r for r in self.repos if folder == r or r in folder.parents]
            if not around:
                raise subprocess.CalledProcessError(128, cmd)
            root = max(around, key=lambda r: len(r.parts))  # git answers with the innermost repository
            return subprocess.CompletedProcess(cmd, 0, stdout=f"{root}\n")
        self.gh_in.append(Path(kwargs["cwd"]))
        if self.gh_fails:
            raise FileNotFoundError("gh")
        heads = self.repos[Path(kwargs["cwd"])]
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps([{"headRefName": h} for h in heads]))


def run_list(capsys, runner: FakeRunner, *args: str) -> list[str]:
    code = main(["list", "--today", TODAY.isoformat(), *args], run=runner)
    out = capsys.readouterr().out
    assert code == 0, out
    return out.splitlines()


# --- the list -------------------------------------------------------------------------------------------------------------


def test_list_shows_the_dated_decisions_of_every_base_in_the_period_newest_first(kbdd, capsys):
    lines = run_list(capsys, FakeRunner({}))
    assert lines[0] == "Decisions, last 2 weeks"
    assert lines[2:6] == [
        f"{day(0)}  internal  Today",
        f"{day(2)}  me        In me",
        f"{day(3)}  client    The client's",
        f"{day(13)}  internal  Thirteen days ago",
    ]


def test_list_counts_undated_decisions_in_one_line(kbdd, capsys):
    assert "date unknown: 2 in internal, me" in run_list(capsys, FakeRunner({}))


def test_list_period_follows_weeks(kbdd, capsys):
    lines = run_list(capsys, FakeRunner({}), "--weeks", "1")
    assert lines[0] == "Decisions, last 1 week"
    assert not any("Thirteen" in line for line in lines)


def test_list_says_so_when_the_period_is_empty(kbdd, capsys):
    data = json.loads(Path(os.environ["FAKE_KBDD_DATA"]).read_text())
    for notes in data["notes"].values():
        notes[:] = [n for n in notes if not n["path"].rsplit("/", 1)[-1][0].isdigit()]
    Path(os.environ["FAKE_KBDD_DATA"]).write_text(json.dumps(data))
    assert "none" in run_list(capsys, FakeRunner({}))


def test_list_counts_open_journal_prs_once_per_repository_of_a_base_with_decisions(kbdd, capsys):
    # internal and me share one repository; plain declares no decision type, so its repository is never asked.
    shared, client, plain = kbdd["internal"].parent, kbdd["client"], kbdd["plain"]
    runner = FakeRunner({shared: ["journal/a", "feat/x"], client: ["journal/b", "journal/c"], plain: ["journal/z"]})
    lines = run_list(capsys, runner)
    assert sorted(runner.gh_in) == sorted([shared, client])
    assert lines[-1].endswith("; 3 in open PRs")


def test_list_names_the_bases_where_prs_could_not_be_read(kbdd, capsys):
    lines = run_list(capsys, FakeRunner({kbdd["internal"]: []}, gh_fails=True))
    assert lines[-1].endswith("; 0 in open PRs, not read in internal")


def test_list_never_asks_gh_in_a_repository_without_a_remote(kbdd, capsys):
    # A local repository cannot hold a PR: that is zero, not a failure to read.
    runner = FakeRunner({kbdd["internal"]: ["journal/a"]}, gh_fails=True, local=(kbdd["internal"],))
    lines = run_list(capsys, runner)
    assert runner.gh_in == []
    assert lines[-1].endswith("; 0 in open PRs")


def test_list_counts_unwritten_entries_of_this_session_and_the_offered_ones(kbdd, capsys, sodan_data, tmp_path):
    folder = str(tmp_path / "project")
    state.write_meta("now", cwd=folder, started_at=state.now())
    state.write_meta("before", cwd=folder, started_at=state.now(), ended_at=state.now())
    state.write_meta("elsewhere", cwd=str(tmp_path / "other"), started_at=state.now(), ended_at=state.now())
    for session in ("now", "before", "before", "elsewhere"):
        state.append_entry(session, {"kind": "decision", "title": "x"})
    state.mark_written("before", 0, "base PR")
    args = ("--data", str(sodan_data), "--session", "now", "--cwd", folder)
    assert run_list(capsys, FakeRunner({}), *args)[-1].startswith("waiting: 2 recorded, not yet written")


def test_list_without_a_session_says_the_recorded_ones_were_not_counted(kbdd, capsys):
    assert run_list(capsys, FakeRunner({}))[-1].startswith("waiting: recorded not counted (no --session)")


def test_list_without_kbdd_says_the_memory_is_missing(capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert main(["list"], run=FakeRunner({})) == 1
    assert "the memory is missing" in capsys.readouterr().out


# --- the titles of one base -----------------------------------------------------------------------------------------------


def test_titles_lists_one_base_newest_first_with_paths_and_undated_last(kbdd, capsys):
    assert main(["titles", "--base", "internal"], run=FakeRunner({})) == 0
    assert capsys.readouterr().out.splitlines() == [
        f"{day(0)}  Today  (d/{day(0)}-today.md)",
        f"{day(13)}  Thirteen days ago  (d/{day(13)}-thirteen.md)",
        f"{day(14)}  Fourteen days ago  (d/{day(14)}-fourteen.md)",
        "undated     Undated  (d/undated.md)",
    ]


def test_the_archive_lists_the_closed_decisions_alone(kbdd, capsys):
    assert main(["titles", "--base", "internal", "--closed"]) == 0
    archive = capsys.readouterr().out
    assert main(["titles", "--base", "internal"]) == 0

    assert "Superseded" in archive and len(archive.splitlines()) == 1
    assert "Superseded" not in capsys.readouterr().out


def test_titles_of_a_base_without_a_decision_type_says_so(kbdd, capsys):
    assert main(["titles", "--base", "plain"], run=FakeRunner({})) == 0
    assert capsys.readouterr().out.strip() == "plain declares no decision or adr type"


def test_titles_of_an_unknown_base_fails(kbdd, capsys):
    assert main(["titles", "--base", "nowhere"], run=FakeRunner({})) == 2


# --- the script itself ----------------------------------------------------------------------------------------------------


def test_the_script_runs_by_itself(kbdd):
    out = subprocess.run([str(PLUGIN / "scripts" / "journal.py"), "titles", "--base", "me"], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert "In me" in out.stdout
