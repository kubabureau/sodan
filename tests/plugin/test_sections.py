"""The headings a base gives its required sections, by id: from a vocabulary, and from the command line through kbdd.

The command's kbdd is the fake `kbdd mcp` (fixtures/fake_kbdd.py) put first on PATH, so no test needs kbdd installed.
"""

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest
from sections import DEFAULT_HEADINGS, headings, main

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
FAKE = Path(__file__).parent / "fixtures" / "fake_kbdd.py"

DECISION_IDS = ["decision", "reason", "options-rejected", "source", "closed-by"]


def demand(section, type_=None, status=None, id_=None, label=None, backlink=False, with_id=True):
    """One item of `required` as kbdd's vocabulary gives it; `with_id=False` is an older kbdd, which sends no `id` key."""
    item = {"when": {"type": type_, "status": status}, "section": section, "label": label, "backlink": backlink}
    if with_id:
        item["id"] = id_
    return item


def russian_vocabulary():
    return {
        "types": [{"id": "about", "label": "Обо мне"}, {"id": "decision", "label": "Решения"}],
        "required": [
            demand("Решение", "decision", id_="decision"),
            demand("Причина", "decision", id_="reason"),
            demand("Отвергнутые варианты", "decision", id_="options-rejected"),
            demand("Источник", "decision", id_="source"),
            demand("Моими словами", "about", id_="words"),
            demand("Чем закрыто", status=["superseded"], id_="closed-by", backlink=True),
        ],
    }


def test_ids_map_to_the_bases_headings():
    assert headings(russian_vocabulary(), "decision") == {
        "decision": "Решение",
        "reason": "Причина",
        "options-rejected": "Отвергнутые варианты",
        "source": "Источник",
        "closed-by": "Чем закрыто",
    }


def test_a_demand_without_id_falls_back_by_english_heading():
    """An older kbdd sends no `id`, and a base with ids not declared sends null: both are matched by the English heading."""
    older = {"required": [demand("Reason", "decision", with_id=False)]}
    undeclared = {"required": [demand("Reason", "decision", id_=None)]}
    assert headings(older, "decision")["reason"] == "Reason"
    assert headings(undeclared, "decision")["reason"] == "Reason"
    # A type Sodan writes no sections for: the base's own demand is all that names the id, so the default cannot stand in.
    adr = {"required": [demand("Source", "adr", with_id=False)]}
    assert headings(adr, "adr") == {"source": "Source", "closed-by": "Closed by"}


def test_status_demands_apply_to_every_type():
    """`Closed by` is asked of any superseded note, so a profile note gets the base's heading for it, not the default."""
    assert headings(russian_vocabulary(), "about") == {"words": "Моими словами", "closed-by": "Чем закрыто"}


def test_other_types_demands_are_left_out():
    vocabulary = {"required": [demand("Решение", "decision", id_="decision"), demand("Внимание", "adr", id_="attention")]}
    assert headings(vocabulary, "about") == {"words": "In my words", "closed-by": "Closed by"}


def test_missing_ids_take_the_defaults():
    """A base that declares nothing, as an English base on an older kbdd, still gets every heading its type uses."""
    assert headings({}, "decision") == {i: DEFAULT_HEADINGS[i] for i in DECISION_IDS}
    assert headings({"required": None}, "about") == {"words": "In my words", "closed-by": "Closed by"}
    assert headings({}, "index") == {"closed-by": "Closed by"}


def test_an_english_base_without_ids_gives_the_english_headings():
    """The English starter base read through a kbdd without ids: wrap-up writes the English headings."""
    vocabulary = {
        "required": [
            demand("Decision", "decision", with_id=False),
            demand("Reason", "decision", with_id=False),
            demand("Options rejected", "decision", with_id=False),
            demand("Source", "decision", with_id=False),
            demand("Closed by", status=["superseded"], backlink=True, with_id=False),
        ]
    }
    assert headings(vocabulary, "decision") == {i: DEFAULT_HEADINGS[i] for i in DECISION_IDS}


def test_a_demand_with_an_unknown_heading_and_no_id_is_skipped():
    """No id and no default to match: nothing says which section it is, so no id is guessed for it."""
    vocabulary = {"required": [demand("Context", "decision", with_id=False), demand("Причина", "decision", id_=None)]}
    assert headings(vocabulary, "decision") == {i: DEFAULT_HEADINGS[i] for i in DECISION_IDS}


def test_a_label_demand_gives_no_heading():
    """A label demand asks for a list item `- <label>:`, not a section, and kbdd sends its `section` as null."""
    vocabulary = {"required": [demand(None, "decision", id_="reason", label="Area")]}
    assert headings(vocabulary, "decision")["reason"] == "Reason"


def test_a_declared_id_beyond_the_defaults_is_kept():
    """A base may name a section the plugin does not know yet; a caller that asks for it by id finds it."""
    vocabulary = {"required": [demand("Risks", "decision", id_="risks")]}
    assert headings(vocabulary, "decision")["risks"] == "Risks"


def test_the_first_applying_demand_of_an_id_wins():
    vocabulary = {"required": [demand("Чем закрыто", "about", id_="closed-by"), demand("Closed by", status=["superseded"], id_="closed-by")]}
    assert headings(vocabulary, "about")["closed-by"] == "Чем закрыто"


# --- the command ----------------------------------------------------------------------------------------------------------


@pytest.fixture
def kbdd(tmp_path, monkeypatch):
    """Two bases: `me` in Russian with ids, `old` in English as an older kbdd answers it."""
    old = {"types": [{"id": "decision", "label": "Decisions"}], "required": [demand("Reason", "decision", with_id=False)]}
    data = {"bases": [], "vocabulary": {"me": russian_vocabulary(), "old": old}}
    data_file = tmp_path / "fake-kbdd.json"
    data_file.write_text(json.dumps(data))
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    exe = bin_dir / "kbdd"
    exe.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE}" "$@"\n')
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_KBDD_DATA", str(data_file))


def test_the_command_prints_one_json_object(kbdd, capsys):
    assert main(["--base", "me", "--type", "about"]) == 0
    assert json.loads(capsys.readouterr().out) == {"words": "Моими словами", "closed-by": "Чем закрыто"}


def test_the_command_keeps_the_bases_letters(kbdd, capsys):
    """The skill copies the heading into a note: an escaped `\\u0420` would be written as it stands."""
    main(["--base", "me", "--type", "decision"])
    assert "Решение" in capsys.readouterr().out


def test_the_command_reads_a_base_of_an_older_kbdd(kbdd, capsys):
    assert main(["--base", "old", "--type", "decision"]) == 0
    assert json.loads(capsys.readouterr().out) == {i: DEFAULT_HEADINGS[i] for i in DECISION_IDS}


def test_the_command_fails_on_a_base_kbdd_refuses(kbdd, capsys):
    assert main(["--base", "nowhere", "--type", "decision"]) == 2
    captured = capsys.readouterr()
    assert (captured.out, "kbdd refused base nowhere") == ("", captured.err.split(":")[0])


def test_the_command_without_kbdd_says_the_memory_is_missing(capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert main(["--base", "me", "--type", "decision"]) == 1
    assert "kbdd is not reachable" in capsys.readouterr().out


def test_the_script_runs_by_itself(kbdd):
    out = subprocess.run([str(PLUGIN / "scripts" / "sections.py"), "--base", "me", "--type", "decision"], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout)["reason"] == "Причина"
