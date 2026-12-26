"""The rules of the wrap-up skill that its text must keep: headings by id, and the notes already written committed with the decisions.

The skill is followed by the model, so these tests read its text; each guards a rule whose loss would write a wrong note or lose one.
"""

import re
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
WRAP_UP = (PLUGIN / "skills" / "wrap-up" / "SKILL.md").read_text()
WRITE = WRAP_UP[WRAP_UP.index("## 4. Write") : WRAP_UP.index("## 5. Hand over")]


def test_the_headings_come_from_sections_by_id():
    """A Russian base wants `## Причина`, not `## Reason`: the template names ids, and the headings come from the script."""
    assert '"<plugin>/scripts/sections.py" --base <base> --type decision' in WRITE
    for english in ("Decision", "Reason", "Options rejected", "Source", "Closed by"):
        assert not re.search(rf"^[ \t]*## {english}[ \t]*$", WRITE, re.MULTILINE), f"the template hard-codes ## {english}"
        assert f"`## {english}`" not in WRITE
    for id_ in ("decision", "reason", "options-rejected", "source", "closed-by"):
        assert f"## <{id_} heading>" in WRITE or f"`<{id_} heading>`" in WRITE, id_


def test_the_list_shows_the_notes_written_in_this_session():
    propose = WRAP_UP[WRAP_UP.index("## 2. Propose") : WRAP_UP.index("## 3. Edit")]
    assert "Notes written in this session (<n>)" in propose


def test_a_dropped_written_note_is_said_to_stay_on_disk():
    edit = WRAP_UP[WRAP_UP.index("## 3. Edit") : WRAP_UP.index("## 4. Write")]
    assert "stays on disk" in edit
    assert "summary" in edit


def test_the_pr_mode_copies_a_written_note_and_removes_only_an_identical_copy():
    """A copy left in the base's own tree blocks the `git pull` that brings the merged note: remove it, but never lose a change."""
    assert "into the worktree" in WRITE
    assert "cmp" in WRITE
    assert "byte-identical" in WRITE


def test_the_local_mode_stages_the_written_notes():
    local = WRITE[WRITE.index("**Local mode**") :]
    assert "written notes" in local
    assert "git -C <root> add -- <paths>" in local


def test_a_written_note_entry_is_marked_like_a_decision():
    assert "a written note gets the PR or the commit that holds it" in WRITE


def test_the_skill_names_no_particular_base():
    """A user's base is found by what it holds, never by a base name the skill knows."""
    assert "In `me`" not in WRAP_UP


def test_the_source_section_is_in_the_bases_language():
    """A Russian base gets its Source line in Russian, not from a fixed English template."""
    assert "The whole note is in the base's language" in WRITE
    assert "the source section included" in WRITE
    assert "in the base's language: the session id and date" in WRITE


def test_a_deadline_is_not_taken_out_of_its_base_before_the_merge():
    # The session start reads the base's own tree, so a deadline that waits in a pull request would be silent.
    text = (Path(__file__).resolve().parents[2] / "plugin" / "skills" / "wrap-up" / "SKILL.md").read_text()

    assert "A note of type `deadline` stays in the base's own tree while its PR is open, and with it a changed `.kbdd/data/base.yaml`" in text
