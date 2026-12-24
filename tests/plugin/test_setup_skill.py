"""The rules of the setup skill that its text must keep: nothing changes before the user's "yes", and the answers reach the script whole.

The skill is followed by the model, so these tests read its text; each guards a rule whose loss would change a user's computer unasked,
make the user's base in the wrong place or language, or leave the user without the next step.
"""

import re
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
SKILL = (PLUGIN / "skills" / "setup" / "SKILL.md").read_text()


def section(title: str) -> str:
    start = SKILL.index(f"## {title}")
    end = SKILL.find("\n## ", start + 1)
    return SKILL[start : end if end != -1 else len(SKILL)]


def test_the_skill_is_named_setup():
    assert re.search(r"^name: setup$", SKILL, re.MULTILINE)


def test_apply_runs_only_after_the_users_yes():
    assert 'Never run `apply` before the user said "yes"' in SKILL
    apply = section("5. Apply")
    assert apply.startswith('## 5. Apply\n\nAt "yes"')
    assert 'Wait for "yes"' in section("4. Show the final plan")


def test_a_failure_is_never_fixed_by_hand():
    """A model that "helps" by connecting, disconnecting or deleting could break a base that is not sodan's."""
    talk = section("How to talk")
    assert "never try to fix it with commands of your own" in talk
    for move in ("`kbdd connect`", "`kbdd disconnect`", "`~/.claude/CLAUDE.md` by hand", "delete or move folders"):
        assert move in talk, move


def test_the_plugin_folder_is_found_on_a_first_install():
    """On the first install the session start has not run, so there is no `sodan plugin:` line to read."""
    where = section("Where the plugin is")
    assert "`sodan plugin: <folder>`" in where
    assert "two levels up from this skill's own folder" in where


def test_the_skill_names_no_one_system_as_the_users_computer():
    """Setup runs on macOS and Linux: "the Mac" for the user's computer would send a Linux user to Apple's dialog."""
    assert "the Mac" not in SKILL
    start = section("Where the plugin is")
    assert "with the `python3` of the computer" in start
    assert "On a Mac" in start and "Command Line Tools" in start
    assert "On Linux" in start and "the system's package manager" in start
    assert "On Windows" in start and "does not support Windows yet" in start


def test_a_python_older_than_the_floor_is_the_users_to_replace():
    """setup.py refuses a python3 older than 3.9 in its first lines, and one older than 3.6 cannot even read it."""
    start = section("Where the plugin is")
    assert '"sodan needs Python 3.9 or newer"' in start  # the script's own words, so the model knows the answer when it sees it
    assert "`SyntaxError`" in start and "`python3 --version`" in start
    assert "the user runs them" in start
    assert "Never replace the system's own `python3`" in start


def test_a_program_the_user_must_install_is_guided_and_then_checked_by_the_script():
    """Where setup cannot install a program itself, the user does it with the model's guidance, and the script checks the result."""
    show = section("2. Show the plan")
    assert "asks the user to install a program" in show
    for program in ("git", "`python3`", "npm", "Node"):
        assert program in show, program
    assert "the user runs them" in show
    assert "run the plan again: the script checks the result itself" in show
    assert "do not install programs" in section("How to talk")  # guiding is not installing


def test_the_plan_is_read_as_json_first():
    assert '"<plugin>/scripts/setup.py" plan --json' in section("1. Look")


def test_questions_are_asked_only_for_the_starter_base_and_one_at_a_time():
    ask = section("3. Ask only what the plan needs")
    assert "only when the plan has a change with `step` `starter-base`" in ask
    assert "one at a time" in ask
    assert "Ask one question at a time" in section("How to talk")


def test_the_answers_have_the_plans_defaults():
    ask = section("3. Ask only what the plan needs")
    # The script chooses the folder's default by what the home holds, so the skill reads it from the plan and does not guess it.
    assert "Default: the folder that the plan's `starter-base` change names" in ask
    assert "`~/Documents/Sodan/me`" in ask and "`~/Sodan/me`" in ask
    assert "Default: `me`" in ask
    assert "Default: the language the user writes to you in" in ask


def test_a_language_without_words_gets_words_written_and_shown():
    ask = section("3. Ask only what the plan needs")
    assert '"<plugin>/scripts/starter_base.py" languages' in ask
    assert "<plugin>/starter/languages/en.json" in ask
    for key in ("`headings`", "`types`", "`readme`"):
        assert key in ask, key
    assert "Show the user the headings and names" in ask
    assert "--words <file>" in ask


def test_apply_gets_the_same_answers_as_the_final_plan():
    answers = '--starter-folder "<folder>" --name <name> --language <code> [--words <file>]'
    assert f'"<plugin>/scripts/setup.py" plan --json {answers}' in section("4. Show the final plan")
    assert f'"<plugin>/scripts/setup.py" apply {answers}' in section("5. Apply")
    assert "exactly the same answers" in section("5. Apply")


def test_a_warning_in_the_details_is_shown_before_the_yes():
    show = section("2. Show the plan")
    assert "an edit made there is lost" in show
    assert "**red**" in show


def test_the_end_confirms_restarts_and_offers_the_interview():
    end = section("6. Confirm and finish")
    assert '"<plugin>/scripts/setup.py" plan` (without `--json`)' in end
    assert "`sodan is set up`" in end
    assert "Restart Claude Code" in end
    assert "`/sodan:interview`" in end
