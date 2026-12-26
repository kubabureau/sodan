"""The two bases sodan ships: the system's base `sodan`, read by every user, and the starter base that setup copies for a new user."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
SYSTEM = PLUGIN / "base"
STARTER = PLUGIN / "starter"

kbdd = pytest.mark.skipif(shutil.which("kbdd") is None, reason="kbdd is not on PATH")

# Shapes that would mean someone's own data reached a base every user receives: a home folder, an e-mail address, a tracker id.
PRIVATE = re.compile(r"/Users/|/home/|[\w.+-]+@[\w-]+\.[a-z]{2,}|\b[A-Z]{2,5}-\d+\b")

DECISION_NOTE = """---
type: decision
status: accepted
updated: 2026-12-19
source: Claude Code session trial, 2026-12-19
---

# A first decision

## Decision
The user keeps a journal of decisions.

## Reason
To know later why a choice was made.

## Options rejected
None considered.

## Source
Session trial of 2026-12-19. The user: "yes".
"""


def declaration(root):
    return yaml.safe_load((root / ".kbdd" / "data" / "base.yaml").read_text())


def check(root):
    return subprocess.run(["kbdd", "check", str(root)], capture_output=True, text=True)


def fragment_of(type_id):
    """The `base.yaml` fragment that the system's base gives for a type: one source for every base that declares it."""
    text = (SYSTEM / "types" / f"{type_id}.md").read_text()
    block = re.search(r"```yaml\n(.*?)```", text, re.S)
    assert block, f"types/{type_id}.md holds the fragment in a yaml block"
    return yaml.safe_load(block.group(1))


def test_system_base_is_named_sodan_and_english():
    base = declaration(SYSTEM)
    assert base["name"] == "sodan"
    assert base["language"] == "en"


def test_session_rules_live_in_the_system_base():
    assert (SYSTEM / "rules" / "session.md").is_file()
    assert not (PLUGIN / "rules.md").exists(), "the rules have one source"


@pytest.mark.parametrize("root", [SYSTEM, STARTER], ids=["system", "starter"])
def test_shipped_bases_hold_no_private_data(root):
    found = [f"{p.relative_to(root)}: {m.group(0)}" for p in root.rglob("*") if p.is_file() for m in [PRIVATE.search(p.read_text())] if m]
    assert found == []


@kbdd
def test_system_base_passes_check():
    result = check(SYSTEM)
    assert result.returncode == 0, result.stdout + result.stderr


def test_starter_declares_what_a_new_user_needs():
    base = declaration(STARTER)
    assert base["name"] == "me"
    assert [t["id"] for t in base["types"]] == ["about", "decision", "deadline", "index"]
    assert base["bases"] == {"sodan": "sodan"}
    assert set(base["knowledge"]) == {"README.md", "profile", "decisions", "deadlines"}


@pytest.mark.parametrize("type_id", ["decision", "deadline"])
def test_starter_requires_what_the_type_says(type_id):
    fragment = fragment_of(type_id)
    base = declaration(STARTER)
    for rule in fragment["required"]:
        assert rule in base["required"]


@kbdd
def test_a_new_users_base_passes_check_and_takes_a_decision(tmp_path):
    base = tmp_path / "me"
    shutil.copytree(STARTER, base)
    assert check(base).returncode == 0, check(base).stdout

    (base / "decisions" / "2026-12-19-a-first-decision.md").write_text(DECISION_NOTE)
    result = check(base)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "2 notes" in result.stdout, "the README and the decision"


RUSSIAN_DECISION_NOTE = """---
type: decision
status: accepted
updated: 2026-12-19
source: сессия Claude Code, 2026-12-19
---

# Первое решение

## Решение
Я веду журнал решений.

## Причина
Чтобы потом знать, почему был сделан выбор.

## Отвергнутые варианты
Других вариантов не было.

## Источник
Сессия 2026-12-19. Мои слова: «да».
"""

RUSSIAN_ABOUT_NOTE = """---
type: about
updated: 2026-12-19
---

# Работа

Работаю аналитиком в небольшой компании и думаю о смене работы.

## Моими словами
- 2026-12-19: «Я аналитик, и мне хочется большего».
"""


@kbdd
def test_a_russian_users_base_takes_a_decision_and_a_profile_note(tmp_path):
    from starter_base import make_starter

    base = tmp_path / "me"
    make_starter(STARTER, base, "me", "ru")
    (base / "decisions" / "2026-12-19-pervoe-reshenie.md").write_text(RUSSIAN_DECISION_NOTE)
    (base / "profile" / "work.md").write_text(RUSSIAN_ABOUT_NOTE)
    result = check(base)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "3 notes" in result.stdout, "the README, the decision and the profile note"


@kbdd
def test_a_profile_note_without_the_users_words_fails_check(tmp_path):
    from starter_base import make_starter

    base = tmp_path / "me"
    make_starter(STARTER, base, "me", "ru")
    (base / "profile" / "work.md").write_text(RUSSIAN_ABOUT_NOTE.split("## Моими словами")[0])
    result = check(base)
    assert result.returncode != 0
    assert "Моими словами" in result.stdout + result.stderr
