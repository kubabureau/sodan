"""The managed block of ~/.claude/CLAUDE.md: setup rewrites only the lines between its markers; every other byte is the user's."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from setup_block import BEGIN, END, BlockError, ManagedBlock, block_text, merge
from setup_model import Answers, Context, StepFailed

from .fake_machine import FakeMachine

PLUGIN = Path(__file__).resolve().parents[3] / "plugin"
BLOCK = f"{BEGIN}\n## Sodan\n\nnew rule\n{END}\n"
OLD_BLOCK = f"{BEGIN}\n## Sodan\n\nold rule\n{END}\n"


def test_block_text_is_the_rules_fenced_block_between_the_markers():
    block = block_text(PLUGIN)
    lines = block.splitlines()
    assert (lines[0], lines[1], lines[-1]) == (BEGIN, "## Sodan", END)
    assert block.endswith(f"{END}\n")
    assert "```" not in block


def test_absent_file_becomes_the_block():
    assert merge(None, BLOCK) == BLOCK
    assert merge("", BLOCK) == BLOCK


@pytest.mark.parametrize(("mine", "joint"), [("# Mine\n\nrule\n", "\n"), ("# Mine\nrule", "\n\n"), ("# Mine\n\n", "")])
def test_file_without_block_gets_it_after_one_blank_line(mine, joint):
    assert merge(mine, BLOCK) == mine + joint + BLOCK


def test_old_block_among_user_lines_changes_alone():
    before = "# My rules\n\n- one\r\n- two, with   trailing spaces   \n\n"
    after = "\n## More of mine\n\nno newline at the end"
    merged = merge(before + OLD_BLOCK + after, BLOCK)
    assert merged == before + BLOCK + after
    assert merge(merged, BLOCK) == merged  # a second run changes nothing


@pytest.mark.parametrize(
    "broken",
    [
        f"mine\n{BEGIN}\nhalf a block\n",
        f"mine\nhalf a block\n{END}\n",
        f"{END}\nmine\n{BEGIN}\n",
        OLD_BLOCK + "mine\n" + OLD_BLOCK,
    ],
    ids=["begin only", "end only", "end before begin", "two blocks"],
)
def test_broken_markers_are_refused(broken):
    with pytest.raises(BlockError, match="advisor:"):
        merge(broken, BLOCK)


# --- the step -------------------------------------------------------------------------------------------------------------


def context(home: Path) -> Context:
    return Context(FakeMachine(home), PLUGIN, Answers(home / "me"))


def claude_md(home: Path) -> Path:
    return home / ".claude" / "CLAUDE.md"


def test_step_plans_the_added_lines_and_writes_the_block(tmp_path):
    ctx = context(tmp_path)
    change = ManagedBlock().check(ctx)
    assert change is not None and "~/.claude/CLAUDE.md" in change.summary
    assert "+ ## Sodan" in change.details
    ManagedBlock().apply(ctx)
    assert claude_md(tmp_path).read_text() == block_text(PLUGIN)
    assert ManagedBlock().check(ctx) is None


def test_step_shows_what_an_update_removes_and_adds(tmp_path):
    path = claude_md(tmp_path)
    path.parent.mkdir()
    path.write_text("mine\n\n" + block_text(PLUGIN).replace("## Sodan", "## Sodan, old"))
    change = ManagedBlock().check(context(tmp_path))
    assert change is not None and change.summary.startswith("Update")
    assert change.details[:2] == ["- ## Sodan, old", "+ ## Sodan"]


def test_step_keeps_the_files_mode_and_writes_through_a_link(tmp_path):
    real = tmp_path / "dotfiles" / "CLAUDE.md"
    real.parent.mkdir()
    real.write_text("mine\n")
    real.chmod(0o640)
    claude_md(tmp_path).parent.mkdir()
    os.symlink(real, claude_md(tmp_path))
    ManagedBlock().apply(context(tmp_path))
    assert claude_md(tmp_path).is_symlink()
    assert real.read_text() == "mine\n\n" + block_text(PLUGIN)
    assert real.stat().st_mode & 0o777 == 0o640


def test_merge_appends_after_a_crlf_blank_line_without_another():
    block = BLOCK.replace("\n", "\r\n")
    assert merge("# Mine\r\n\r\n", BLOCK) == "# Mine\r\n\r\n" + block
    assert merge("# Mine\r\n", BLOCK) == "# Mine\r\n\r\n" + block


@pytest.mark.parametrize("with_block", [False, True], ids=["first run", "update"])
def test_a_crlf_file_keeps_every_byte_outside_the_block(tmp_path, with_block):
    path = claude_md(tmp_path)
    path.parent.mkdir()
    before = b"# Mine\r\n\r\n- one\r\n- two  \r\n"
    after = b"\r\n## More of mine\r\nno line end at the end"
    old = OLD_BLOCK.replace("\n", "\r\n").encode() if with_block else b""
    path.write_bytes(before + old + after)
    ctx = context(tmp_path)
    ManagedBlock().apply(ctx)
    block = block_text(PLUGIN).replace("\n", "\r\n").encode()  # the block takes the file's own line end
    expected = before + block + after if with_block else before + after + b"\r\n\r\n" + block  # one blank line before a new block
    assert path.read_bytes() == expected
    assert ManagedBlock().check(ctx) is None  # a second run changes nothing


def test_step_with_broken_markers_plans_the_problem_and_touches_nothing(tmp_path):
    path = claude_md(tmp_path)
    path.parent.mkdir()
    path.write_text(f"mine\n{BEGIN}\n")
    change = ManagedBlock().check(context(tmp_path))
    assert change is not None and "broken" in change.summary
    with pytest.raises(StepFailed, match="advisor:end"):
        ManagedBlock().apply(context(tmp_path))
    assert path.read_text() == f"mine\n{BEGIN}\n"
