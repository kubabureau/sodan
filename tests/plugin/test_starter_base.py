"""The starter base made in the user's language: the template's headings, type labels and README replaced from a dictionary.

The kbdd-marked tests run the real `kbdd check` on a made base; KBDD_HOME points at a temporary folder (conftest), so the
machine's registry is never touched.
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from sections import DEFAULT_HEADINGS
from starter_base import available_languages, main, make_starter

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
TEMPLATE = PLUGIN / "starter"
SCRIPT = PLUGIN / "scripts" / "starter_base.py"

kbdd = pytest.mark.skipif(shutil.which("kbdd") is None, reason="kbdd is not on PATH")

RUSSIAN_HEADINGS = {
    "decision": "Решение",
    "reason": "Причина",
    "options-rejected": "Отвергнутые варианты",
    "source": "Источник",
    "closed-by": "Чем закрыто",
    "words": "Моими словами",
    "what-happens": "Что случится",
    "what-to-do": "Что сделать",
    "how-to-check": "Как проверить",
}

# The ids each type's notes carry; `closed-by` is asked of any superseded note, so it applies to every type.
IDS_BY_TYPE = {
    "decision": ["decision", "reason", "options-rejected", "source"],
    "about": ["words"],
    "deadline": ["what-happens", "what-to-do", "how-to-check"],
    None: ["closed-by"],
}


def declaration(root):
    return yaml.safe_load((root / ".kbdd" / "data" / "base.yaml").read_text())


def check(root):
    return subprocess.run(["kbdd", "check", str(root)], capture_output=True, text=True)


def german_words():
    return {
        "headings": {
            "decision": "Entscheidung",
            "reason": "Grund",
            "options-rejected": "Verworfene Optionen",
            "source": "Quelle",
            "closed-by": "Abgelöst durch",
            "words": "In meinen Worten",
            "what-happens": "Was geschieht",
            "what-to-do": "Was zu tun ist",
            "how-to-check": "Wie man es prüft",
        },
        "types": {"about": "Über mich", "decision": "Entscheidungen", "deadline": "Fristen", "index": "Verzeichnisse"},
        "readme": "# Über mich\n\nMeine eigene Basis.\n",
    }


def test_the_template_declares_every_id():
    base = declaration(TEMPLATE)
    for type_, ids in IDS_BY_TYPE.items():
        declared = [d["id"] for d in base["required"] if (d.get("when") or {}).get("type") == type_ and "id" in d]
        assert sorted(declared) == sorted(ids), type_
    assert {d["id"]: d["section"] for d in base["required"]} == DEFAULT_HEADINGS


def test_every_dictionary_covers_the_template():
    type_ids = {t["id"] for t in declaration(TEMPLATE)["types"]}
    for path in sorted((TEMPLATE / "languages").glob("*.json")):
        words = json.loads(path.read_text())
        assert set(words) == {"headings", "types", "readme"}, path.name
        assert set(words["headings"]) == set(DEFAULT_HEADINGS), path.name
        assert set(words["types"]) == type_ids, path.name


def test_english_dictionary_is_the_template():
    words = json.loads((TEMPLATE / "languages" / "en.json").read_text())
    base = declaration(TEMPLATE)
    assert words["headings"] == DEFAULT_HEADINGS
    assert words["types"] == {t["id"]: t["label"] for t in base["types"]}
    assert words["readme"] == (TEMPLATE / "README.md").read_text()


def test_english_starter_matches_the_template(tmp_path):
    target = tmp_path / "me"
    make_starter(TEMPLATE, target, "me", "en")
    template_files = sorted(p.relative_to(TEMPLATE) for p in TEMPLATE.rglob("*") if p.is_file() and "languages" not in p.parts)
    assert sorted(p.relative_to(target) for p in target.rglob("*") if p.is_file()) == template_files
    for rel in template_files:
        assert (target / rel).read_bytes() == (TEMPLATE / rel).read_bytes(), rel


def test_russian_starter_has_russian_headings_labels_and_readme(tmp_path):
    target = tmp_path / "я"
    make_starter(TEMPLATE, target, "me", "ru")
    base = declaration(target)
    assert base["language"] == "ru"
    assert {d["id"]: d["section"] for d in base["required"]} == RUSSIAN_HEADINGS
    assert {t["id"]: t["label"] for t in base["types"]} == {"about": "Обо мне", "decision": "Решения", "deadline": "Сроки", "index": "Оглавления"}
    readme = (target / "README.md").read_text()
    assert readme.startswith("# Обо мне\n")
    assert not re.search(r"[A-Za-z]{4,}", re.sub(r"`[^`]*`|sodan", "", readme)), "the README is Russian, except paths and the name"


def test_the_made_declaration_keeps_its_comments(tmp_path):
    target = tmp_path / "me"
    make_starter(TEMPLATE, target, "me", "ru")
    comments = [line for line in (TEMPLATE / ".kbdd" / "data" / "base.yaml").read_text().splitlines() if line.lstrip().startswith("#")]
    made = (target / ".kbdd" / "data" / "base.yaml").read_text().splitlines()
    assert comments and all(c in made for c in comments)


def test_name_and_language_are_written(tmp_path):
    target = tmp_path / "life"
    make_starter(TEMPLATE, target, "life", "en")
    base = declaration(target)
    assert (base["name"], base["language"]) == ("life", "en")


def test_a_regional_code_takes_its_languages_dictionary(tmp_path):
    target = tmp_path / "me"
    make_starter(TEMPLATE, target, "me", "ru-RU")
    base = declaration(target)
    assert base["language"] == "ru-RU"
    assert base["required"][0]["section"] == "Решение"


def test_a_language_without_a_dictionary_needs_words(tmp_path):
    with pytest.raises(ValueError, match="no dictionary for de"):
        make_starter(TEMPLATE, tmp_path / "me", "me", "de")
    assert not (tmp_path / "me").exists()

    make_starter(TEMPLATE, tmp_path / "me", "me", "de", words=german_words())
    base = declaration(tmp_path / "me")
    assert base["language"] == "de"
    assert {d["id"]: d["section"] for d in base["required"]}["closed-by"] == "Abgelöst durch"
    assert {t["id"]: t["label"] for t in base["types"]}["about"] == "Über mich"
    assert (tmp_path / "me" / "README.md").read_text() == "# Über mich\n\nMeine eigene Basis.\n"


@pytest.mark.parametrize(
    ("hole", "named"),
    [
        (lambda w: w["headings"].pop("reason"), "reason"),
        (lambda w: w["types"].pop("index"), "index"),
        (lambda w: w.pop("readme"), "readme"),
        (lambda w: w["headings"].update(reason=" "), "reason"),
    ],
    ids=["heading", "type", "readme", "blank"],
)
def test_words_must_cover_every_id(tmp_path, hole, named):
    words = german_words()
    hole(words)
    with pytest.raises(ValueError, match=named):
        make_starter(TEMPLATE, tmp_path / "me", "me", "de", words=words)
    assert not (tmp_path / "me").exists()


def test_two_ids_never_share_a_heading(tmp_path):
    words = german_words()
    words["headings"]["source"] = "Grund"
    with pytest.raises(ValueError, match="Grund"):
        make_starter(TEMPLATE, tmp_path / "me", "me", "de", words=words)


def test_a_heading_that_yaml_would_misread_is_quoted(tmp_path):
    words = german_words()
    words["headings"]["reason"] = "Grund: warum # so"
    make_starter(TEMPLATE, tmp_path / "me", "me", "de", words=words)
    assert {d["id"]: d["section"] for d in declaration(tmp_path / "me")["required"]}["reason"] == "Grund: warum # so"


@pytest.mark.parametrize("name", ["Me", "my base", "1st", ""])
def test_a_name_kbdd_would_refuse_is_refused(tmp_path, name):
    with pytest.raises(ValueError, match="name"):
        make_starter(TEMPLATE, tmp_path / "me", name, "en")


def test_an_existing_folder_is_never_touched(tmp_path):
    target = tmp_path / "me"
    target.mkdir()
    (target / "mine.md").write_text("my own")
    with pytest.raises(FileExistsError):
        make_starter(TEMPLATE, target, "me", "en")
    assert [p.name for p in target.iterdir()] == ["mine.md"]
    assert (target / "mine.md").read_text() == "my own"


def test_an_empty_folder_is_used(tmp_path):
    target = tmp_path / "me"
    target.mkdir()
    make_starter(TEMPLATE, target, "me", "en")
    assert (target / ".kbdd" / "data" / "base.yaml").is_file()


def test_languages_lists_the_dictionaries(capsys):
    assert available_languages(TEMPLATE) == ["en", "ru"]
    assert main(["languages", "--template", str(TEMPLATE)]) == 0
    assert capsys.readouterr().out.split() == ["en", "ru"]


def test_make_from_the_command_line(tmp_path):
    words = tmp_path / "de.json"
    words.write_text(json.dumps(german_words(), ensure_ascii=False))
    target = tmp_path / "me"
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "make", "--target", str(target), "--name", "me", "--language", "de", "--words", str(words)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert declaration(target)["language"] == "de"
    assert str(target) in result.stdout


def test_make_refuses_with_exit_2_and_a_reason(tmp_path):
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "make", "--target", str(tmp_path / "me"), "--name", "me", "--language", "de"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "no dictionary for de" in result.stderr


@kbdd
@pytest.mark.parametrize("language", ["en", "ru"])
def test_a_made_starter_passes_check(tmp_path, language):
    target = tmp_path / "me"
    make_starter(TEMPLATE, target, "me", language)
    result = check(target)
    assert result.returncode == 0, result.stdout + result.stderr


@kbdd
def test_the_template_passes_check():
    result = check(TEMPLATE)
    assert result.returncode == 0, result.stdout + result.stderr
