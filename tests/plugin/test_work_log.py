"""The rules of the wrap-up skill's work log that its text must keep: who switches it on, what the draft may hold, and what a write may touch.

The skill is followed by the model, so these tests read its text; each guards a rule whose loss would invent a story, tire the user, or
write what they did not accept.
"""

import re
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
WRAP_UP = (PLUGIN / "skills" / "wrap-up" / "SKILL.md").read_text()
WORK_LOG = WRAP_UP[WRAP_UP.index("## Work log") :]


def section(start: str, end: str) -> str:
    return WRAP_UP[WRAP_UP.index(start) : WRAP_UP.index(end)]


def test_only_the_users_rules_switch_it_on():
    assert "only when the user's rules name a log folder" in WORK_LOG
    assert "Without such a rule, say nothing about a log" in WORK_LOG


def test_the_lines_come_from_the_folders_readme():
    assert "`README.md` of the log folder" in WORK_LOG
    assert "Never fall back to lines of your own" in WORK_LOG


def test_a_rule_that_cannot_be_followed_is_named_and_creates_nothing():
    assert "skip the log and name the cause in the summary" in WORK_LOG
    assert "Create neither the folder nor its README" in WORK_LOG


def test_a_session_on_another_subject_is_named_in_the_summary():
    assert "one line in the summary" in WORK_LOG
    assert "asks for a log entry" in WORK_LOG


def test_an_earlier_session_gets_no_entry():
    assert "current session only" in WORK_LOG


def test_the_draft_invents_nothing_and_holds_back_what_is_private():
    assert "Only facts and numbers of this session" in WORK_LOG
    assert "never make one up" in WORK_LOG
    assert "ask about it under the draft" in WORK_LOG


def test_the_users_own_line_is_optional_and_in_their_words():
    assert "A plain yes accepts the draft and skips the user's own line" in WORK_LOG
    assert "leave the line out of the entry" in WORK_LOG
    assert "word for word" in WORK_LOG
    assert "never a finished sentence" in WORK_LOG


def test_help_is_one_short_question():
    assert "ask one short question" in WORK_LOG
    assert "tell a friend over dinner" in WORK_LOG
    assert "write in your own diary" in WORK_LOG


def test_nothing_is_written_before_the_answer_and_earlier_entries_stay():
    assert "Write nothing before the user answers" in WORK_LOG
    assert "never change an entry that is already there" in WORK_LOG
    assert "already tells this session" in WORK_LOG


def test_the_steps_lead_to_the_log():
    """The section stands at the end, so a step that does not point to it is a step that forgets it."""
    assert "Work log" in section("## 2. Propose", "## 3. Edit")
    assert "Work log" in section("## 4. Write", "## 5. Hand over")


def test_a_missing_kbdd_does_not_take_the_log_away():
    assert "the log does not need kbdd" in section("## 2. Propose", "## 3. Edit")


def test_the_skill_names_no_users_log():
    """The folder, its lines and its subjects are the user's: a path, a video platform or a numbered format would be somebody's own."""
    assert not re.search(r"boho|youtube|channel|series|lines? [1-5]\b", WORK_LOG, re.IGNORECASE)
