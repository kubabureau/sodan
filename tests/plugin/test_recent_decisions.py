"""The session start's list of recent decisions: the kbdd client, the bases a folder may see, the filter, and the hook's lines.

Every test talks to a fake `kbdd mcp` (fixtures/fake_kbdd.py) put first on PATH, so none needs kbdd installed.
"""

import json
import os
import stat
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pytest
from kbdd_client import KbddClient, KbddToolError, KbddUnavailable
from recent_decisions import Decision, recent, render, scope

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
FAKE = Path(__file__).parent / "fixtures" / "fake_kbdd.py"
TODAY = date(2026, 12, 10)


def day(days_ago: int) -> str:
    return (TODAY - timedelta(days=days_ago)).isoformat()


def base_yaml(root: Path, name: str) -> None:
    # The file names no neighbour: the scope must come from kbdd's `bases` answer, not from the file.
    (root / ".kbdd" / "data").mkdir(parents=True)
    (root / ".kbdd" / "data" / "base.yaml").write_text(f"name: {name}\nknowledge:\n  - docs\n")


def note(path: str, title: str, type_: str = "decision", status: str = "accepted") -> dict:
    return {"path": path, "type": type_, "status": status, "title": title}


# What each base of the world declares in `bases:`, as kbdd 0.5.0 answers it.
NEIGHBOURS = {"team-notes": {"project": "project", "profile": "profile"}}


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Four bases on disk and a fake kbdd that knows them; returns their roots and a setter for the fake's mode."""
    roots = {
        name: tmp_path / folder
        for name, folder in [("project", "work/project"), ("team-notes", "work/team-notes"), ("profile", "profile"), ("client", "client")]
    }
    for root in roots.values():
        root.mkdir(parents=True)
    base_yaml(roots["project"], "project")  # a public base: it names no neighbour
    base_yaml(roots["team-notes"], "team-notes")
    base_yaml(roots["profile"], "profile")
    base_yaml(roots["client"], "client")
    decision_types = {"types": [{"id": "note", "label": "Notes"}, {"id": "decision", "label": "Decisions"}]}
    data = {
        "bases": [{"name": n, "declares": n, "root": str(r), "knowledge": ["docs"], "neighbours": NEIGHBOURS.get(n, {})} for n, r in roots.items()],
        "vocabulary": {
            "project": {"types": [{"id": "note", "label": "Notes"}]},
            "team-notes": decision_types,
            "profile": {"types": [{"id": "adr", "label": "ADRs"}]},
            "client": decision_types,
        },
        "notes": {
            "project": [note(f"docs/{day(0)}-a.md", "a note, not a decision", type_="note")],
            "team-notes": [
                note(f"ai/decisions/{day(0)}-today.md", "Today's decision"),
                note(f"ai/decisions/{day(6)}-six.md", "Six days ago"),
                note(f"ai/decisions/{day(7)}-seven.md", "Seven days ago"),
                note(f"ai/decisions/{day(0)}-old.md", "Superseded today", status="superseded"),
                note("ai/decisions/undated.md", "No date in the name"),
                note(f"ai/findings/{day(0)}-x.md", "A finding", type_="note"),
            ],
            "profile": [note(f"kb/decisions/{day(1)}-profile.md", "Yesterday in profile", type_="adr")],
            "client": [note(f"decisions/{day(0)}-secret.md", "A client's decision")],
        },
    }
    data_file = tmp_path / "fake-kbdd.json"
    data_file.write_text(json.dumps(data))
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    kbdd = bin_dir / "kbdd"
    kbdd.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE}" "$@"\n')
    kbdd.chmod(kbdd.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_KBDD_DATA", str(data_file))
    return roots


# --- the client ------------------------------------------------------------------------------------------------------------


def test_client_calls_a_tool_and_parses_its_json(world):
    with KbddClient() as kbdd:
        assert [b["name"] for b in kbdd.call("bases")["bases"]] == ["project", "team-notes", "profile", "client"]


def test_client_raises_tool_error_for_a_tool_result_marked_as_error(world):
    with KbddClient() as kbdd, pytest.raises(KbddToolError):
        kbdd.call("notes", base="nowhere")


def test_client_gives_up_at_its_deadline(world, monkeypatch):
    # The hook runs before the first message: a hung kbdd must cost seconds, not the session.
    monkeypatch.setenv("FAKE_KBDD_MODE", "slow")
    started = time.monotonic()
    with KbddClient(timeout=0.5) as kbdd, pytest.raises(KbddUnavailable, match="did not answer"):
        kbdd.call("bases")["bases"]
    assert time.monotonic() - started < 3


def test_client_reports_a_kbdd_that_exits(world, monkeypatch):
    monkeypatch.setenv("FAKE_KBDD_MODE", "crash")
    with pytest.raises(KbddUnavailable), KbddClient(timeout=2) as kbdd:
        kbdd.call("bases")["bases"]


def test_client_reports_a_missing_kbdd(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(KbddUnavailable, match="not found"), KbddClient() as kbdd:
        kbdd.call("bases")["bases"]


# --- which bases a folder sees ----------------------------------------------------------------------------------------------


def test_scope_ignores_the_connections_base_whose_neighbours_are_paths(tmp_path):
    folder = tmp_path / "project"
    folder.mkdir()
    bases = [
        {"name": "project", "declares": "project", "root": str(folder), "knowledge": [], "neighbours": {}},
        {
            "name": "connections",
            "declares": "connections",
            "root": str(tmp_path / "registry"),
            "knowledge": [],
            "neighbours": {"project": str(folder)},
        },
    ]
    assert names(scope(bases, folder)) == {"project"}


def names(bases: list[dict]) -> set[str]:
    return {b["name"] for b in bases}


def test_scope_adds_the_bases_that_name_this_one_as_a_neighbour(world):
    # The public base names no neighbour; its decisions live in the private base that names it.
    with KbddClient() as kbdd:
        seen = scope(kbdd.call("bases")["bases"], world["project"] / "src" / "deep")
    assert names(seen) == {"project", "team-notes"}


def test_scope_adds_the_declared_neighbours(world):
    with KbddClient() as kbdd:
        seen = scope(kbdd.call("bases")["bases"], world["team-notes"])
    assert names(seen) == {"team-notes", "project", "profile"}


def test_scope_never_reaches_an_unrelated_base(world):
    with KbddClient() as kbdd:
        for root in ("project", "team-notes", "profile"):
            assert "client" not in names(scope(kbdd.call("bases")["bases"], world[root]))


def test_scope_of_a_folder_in_no_base_is_empty(world, tmp_path):
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    with KbddClient() as kbdd:
        assert scope(kbdd.call("bases")["bases"], outside) == []


def test_scope_picks_the_innermost_base(world):
    nested = world["team-notes"] / "inner"
    nested.mkdir()
    base_yaml(nested, "inner")
    with KbddClient() as kbdd:
        bases = kbdd.call("bases")["bases"] + [{"name": "inner", "declares": "inner", "root": str(nested), "knowledge": []}]
        assert names(scope(bases, nested / "x")) == {"inner"}


# --- the list ------------------------------------------------------------------------------------------------------------


def test_recent_keeps_dated_decisions_of_the_last_seven_days_newest_first(world):
    with KbddClient() as kbdd:
        bases, found = recent(kbdd, world["team-notes"], today=TODAY)
    assert bases == ["team-notes", "project", "profile"]
    assert [d.title for d in found] == ["Today's decision", "Yesterday in profile", "Six days ago"]
    assert found[1] == Decision(day(1), "profile", "Yesterday in profile", "kb/decisions/" + day(1) + "-profile.md")


def test_recent_from_the_public_base_sees_the_private_decisions(world):
    with KbddClient() as kbdd:
        _, found = recent(kbdd, world["project"], today=TODAY)
    assert [d.title for d in found] == ["Today's decision", "Six days ago"]


def test_recent_skips_a_base_whose_tools_fail(world):
    data_file = Path(os.environ["FAKE_KBDD_DATA"])
    data = json.loads(data_file.read_text())
    del data["notes"]["profile"]
    data_file.write_text(json.dumps(data))
    with KbddClient() as kbdd:
        _, found = recent(kbdd, world["team-notes"], today=TODAY)
    assert "Yesterday in profile" not in [d.title for d in found]
    assert "Today's decision" in [d.title for d in found]


def test_render_names_the_bases_and_lists_each_decision():
    lines = render(["team-notes", "project"], [Decision("2026-12-10", "team-notes", "T", "a/b.md")])
    assert lines[0].startswith("Sodan: decisions of the last 7 days in team-notes, project.")
    assert lines[1] == "  2026-12-10  team-notes  T  (a/b.md)"


def test_render_caps_the_list_and_points_to_the_journal():
    many = [Decision("2026-12-10", "b", f"T{i}", f"p{i}.md") for i in range(13)]
    lines = render(["b"], many)
    assert len(lines) == 1 + 10 + 1
    assert lines[-1] == "Sodan: 3 more; /sodan:journal lists them."


def test_render_says_when_there_is_nothing_recent():
    assert render(["profile"], []) == ["Sodan: no decisions in the last 7 days in profile."]


def test_render_says_when_the_folder_is_in_no_base():
    assert render([], []) == ["Sodan: this folder is in no kbdd base, so no recent decisions are shown."]


# --- the hook ------------------------------------------------------------------------------------------------------------


def run_start(cwd: Path, plugin_data: Path, tmp_path: Path) -> subprocess.CompletedProcess:
    data = {
        "session_id": "NOW",
        "cwd": str(cwd),
        "transcript_path": str(tmp_path / "x.jsonl"),
        "hook_event_name": "SessionStart",
        "source": "startup",
    }
    env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(PLUGIN)}
    return subprocess.run(
        [sys.executable, str(PLUGIN / "hooks" / "session_start.py")], input=json.dumps(data), capture_output=True, text=True, env=env
    )


def test_hook_lists_the_recent_decisions_after_the_rules(world, plugin_data, tmp_path):
    out = run_start(world["project"], plugin_data, tmp_path)
    lines = out.stdout.splitlines()
    assert out.returncode == 0
    assert lines[0] == "Sodan session: NOW"
    # The hook takes today's date, so the list may be empty on another day; the bases it names do not change.
    assert any("the last 7 days in project, team-notes." in line for line in lines)
    assert "A client's decision" not in out.stdout


def test_hook_says_the_bases_are_out_of_reach_without_kbdd(plugin_data, tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    out = run_start(tmp_path, plugin_data, tmp_path)
    lines = out.stdout.splitlines()
    assert out.returncode == 0
    assert lines[0] == "Sodan session: NOW"
    assert lines[-1].startswith("Sodan: kbdd is not reachable")


def test_recent_never_lists_the_notes_of_a_base_without_decision_types(world):
    # Some bases hold thousands of notes and no decisions; their notes must not even be asked for.
    data_file = Path(os.environ["FAKE_KBDD_DATA"])
    data = json.loads(data_file.read_text())
    data["notes"]["project"].append(note(f"docs/{day(0)}-stray.md", "A decision in a base that declares none"))
    data_file.write_text(json.dumps(data))
    with KbddClient() as kbdd:
        _, found = recent(kbdd, world["project"], today=TODAY)
    assert "A decision in a base that declares none" not in [d.title for d in found]


def test_recent_puts_the_folders_base_first_within_a_day(world):
    # "Aaa" sorts before "Today's" by title, but the session stands in team-notes, so its own decision leads the day.
    data_file = Path(os.environ["FAKE_KBDD_DATA"])
    data = json.loads(data_file.read_text())
    data["notes"]["profile"].append(note(f"kb/decisions/{day(0)}-aaa.md", "Aaa in profile", type_="adr"))
    data_file.write_text(json.dumps(data))
    with KbddClient() as kbdd:
        _, found = recent(kbdd, world["team-notes"], today=TODAY)
    assert [d.title for d in found][:2] == ["Today's decision", "Aaa in profile"]
