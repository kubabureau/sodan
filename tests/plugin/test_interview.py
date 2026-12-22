"""The rules of the interview skill that its text must keep: the technique, the user's yes before a write, and the write paths.

The skill is followed by the model, so these tests read its text; each guards a rule whose loss would write what the user never
accepted, bias the user's answers, or lose a note.
"""

import re
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
SKILL = (PLUGIN / "skills" / "interview" / "SKILL.md").read_text()


def section(start: str, end: str) -> str:
    return SKILL[SKILL.index(start) : SKILL.index(end)]


def test_the_opening_says_the_four_points_before_the_first_question():
    opening = section("## 2. The opening", "## 3. The areas")
    for point in ("fifteen minutes", '"yes"', '"enough"', "unanswered", "on this computer", "through Claude"):
        assert point in opening, point


def test_the_technique_rules_are_kept():
    """Naming example answers pulls the user toward agreeing; two questions at once get one answered."""
    technique = section("**The rules of technique.**", "## 5. Proposing a note")
    assert "one question per message" in technique.lower()
    assert "Never give example answers" in technique
    assert "concrete case in the past" in technique
    assert '"And what else?"' in technique
    assert "Reflect before you move on" in technique
    assert "Write only what the user said" in technique


def test_the_checklist_is_never_read_out():
    areas = section("## 3. The areas", "## 4. The conversation")
    assert "Never read it out" in areas
    for path in ("profile/work.md", "profile/goals.md", "profile/limits.md", "profile/values.md"):
        assert path in areas, path


def test_a_note_is_written_only_after_yes_and_then_recorded():
    """The note is saved at the yes, and the decision file gets its entry so that wrap-up commits it."""
    propose = section("## 5. Proposing a note", "## 6. The end")
    assert "At the user's \"yes\", write it with kbdd's `save_note`" in propose
    assert '"kind": "note"' in propose
    assert propose.index("save_note") < propose.index('"kind": "note"')


def test_headings_come_from_sections_and_none_is_hard_coded():
    assert '"<plugin>/scripts/sections.py" --base <base> --type about' in SKILL
    assert '"<plugin>/scripts/sections.py" --base <base> --type decision' in SKILL
    for english in ("In my words", "Decision", "Reason", "Options rejected", "Source"):
        assert not re.search(rf"^[ \t]*## {english}[ \t]*$", SKILL, re.MULTILINE), f"the skill hard-codes ## {english}"


def test_the_past_decision_goes_through_the_decision_file():
    propose = section("**The past decision**", "**The live decision**")
    assert "not written with `save_note`" in propose
    assert "Wrap-up writes it" in propose


def test_the_end_runs_wrap_up_and_offers_what_comes_next():
    end = section("## 6. The end", "## Without the session start")
    assert "fifteenth" in end
    assert "One reflection" in end
    assert "talk the live decision through" in end
    assert "deeper interview" in end
    assert "`wrap-up`" in end


def test_without_hooks_the_interview_still_writes_and_says_what_is_not_committed():
    """Every skill works without hooks; the hook is a safety net, never the only path."""
    fallback = SKILL[SKILL.index("## Without the session start") :]
    assert "save_note" in fallback
    assert "not committed" in fallback


def test_the_skill_cites_no_book_or_author():
    """The sources of the technique are unverified; a public skill makes no claim nobody checked."""
    names = r"McAdams|Miller|Rollnick|Fitzpatrick|Mom Test|Moesta|Jobs to Be Done|Bungay|Coaching Habit|\bGROW\b|\bSTAR\b|motivational interviewing"
    assert not re.search(names, SKILL, re.IGNORECASE)


def test_a_note_speaks_in_the_first_person_and_adds_no_fact():
    """Persona runs: a third-person profile beside a first-person decision; "your own shop" from a user who said "the shop"."""
    propose = section("## 5. Proposing a note", "## 6. The end")
    assert "in the first person, as the user would write it about themselves" in propose
    assert "Build the note from the quotes" in propose
    assert "A sentence with no quote behind it is cut" in propose
    assert "an absence the user never stated" in propose


def test_the_future_is_reached_through_the_past_and_an_empty_area_stays_empty():
    technique = section("**The rules of technique.**", "## 5. Proposing a note")
    assert "An area about the future is reached through the past too" in technique
    assert "Do not fill the area with your reading of other answers" in technique


def test_wrap_up_comes_before_the_advice_begins():
    """A user who says "let's talk it through" is left without an answer when wrap-up comes last."""
    end = section("## 6. The end", "## Without the session start")
    assert end.index("**Wrap-up.**") < end.index("**The next steps.**")
    assert "**What was written.**" not in end, "the close repeated wrap-up's list"
    assert "the advice begins" in end


def test_the_skills_own_examples_ask_one_question_each():
    """Interviewers copy the skill's own two-question example when it is there to copy."""
    for quoted in re.findall(r'"([^"]*\?[^"]*)"', SKILL):
        assert quoted.count("?") <= 1, quoted


def test_an_agreed_reflection_is_not_the_users_words():
    propose = section("## 5. Proposing a note", "## 6. The end")
    assert "a reflection of yours that the user accepted with a short" in propose
    assert "never a reflection of yours" in propose
    assert "What you write is exactly what you showed" in propose


def test_the_check_in_is_counted():
    end = section("## 6. The end", "## Without the session start")
    assert "Count your questions about the user" in end and "At the fifteenth" in end


def test_an_edit_needs_no_second_entry_and_the_count_is_defined():
    propose = section("## 5. Proposing a note", "## 6. The end")
    assert "a later edit of the same file in the same session needs no second entry" in propose
    end = section("## 6. The end", "## Without the session start")
    assert 'a reflection, a proposal and "Write it?" do not' in end


def test_the_check_in_has_a_mark_that_cannot_be_miscounted():
    """A model passes the fifteenth question with no check-in unless the mark is one it keeps: the third proposal."""
    end = section("## 6. The end", "## Without the session start")
    assert "when you have proposed the third new note" in end


def test_each_summary_sentence_is_traced_before_a_proposal():
    propose = section("## 5. Proposing a note", "## 6. The end")
    assert "Before each proposal, go through the summary sentence by sentence" in propose
    assert "Keep the user's hedges" in propose


def test_the_user_is_not_stopped_early_nor_told_what_they_did_not_say():
    """An edit counted toward the check-in stops a user early; a computed date and a name never given put words in the user's mouth."""
    end = section("## 6. The end", "## Without the session start")
    assert "an edit of a note already written does not count" in end
    assert "never a date you worked out" in SKILL
    assert "Call the user only by a name the user gave" in SKILL
    assert "Once the user has said they must stop, propose nothing more" in SKILL
    assert "An area the user has nothing for is closed without it" in SKILL
