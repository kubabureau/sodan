"""Setup's last step: sodan's managed block in the user's ~/.claude/CLAUDE.md, between `<!-- advisor:begin -->` and `<!-- advisor:end -->`.

The block's text is the fenced block of base/rules/global-claude-md.md in the system base, so the rules have one source. Setup rewrites
only what lies between the markers; every other byte of the file is the user's and stays as it is. A file whose markers do not make
exactly one block is refused, because guessing which lines are sodan's could remove a line of the user's.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import difflib
import os
import re
import shutil
import tempfile
from pathlib import Path

from setup_model import Change, Context, StepFailed

BEGIN = "<!-- advisor:begin -->"
END = "<!-- advisor:end -->"
SOURCE = Path("base") / "rules" / "global-claude-md.md"
SHOWN = "~/.claude/CLAUDE.md"


class BlockError(ValueError):
    """The file's markers do not make exactly one block; the message says what to fix by hand."""


def block_text(plugin: Path) -> str:
    """The fenced `markdown` block under `## The block` of the rule, between the markers, ending with a newline."""
    rule = (plugin / SOURCE).read_text()
    match = re.search(r"^## The block\n.*?^```markdown\n(.*?)^```[ \t]*$", rule, re.MULTILINE | re.DOTALL)
    if match is None:
        raise StepFailed(f"{SOURCE} in the plugin has no fenced block under `## The block`; the plugin is damaged. Reinstall sodan.")
    return f"{BEGIN}\n{match[1]}{END}\n"


def line_end(text: str) -> str:
    """The file's own line end, as its first line ends: CRLF or LF."""
    first = text.find("\n")
    return "\r\n" if first > 0 and text[first - 1] == "\r" else "\n"


def merge(existing: str | None, block: str) -> str:
    """The file with `block` in place: appended after one blank line when absent, or put between the markers of the old one.

    `existing` is the file's text as it is on disk (read with `newline=""`); the block takes the file's own line end, so a CRLF
    file stays CRLF and a second run finds nothing to change.
    """
    if not existing:
        return block
    eol = line_end(existing)
    block = block.replace("\n", eol)
    begins, ends = existing.count(BEGIN), existing.count(END)
    if begins == 0 and ends == 0:
        joint = "" if existing.endswith(eol * 2) else eol if existing.endswith(eol) else eol * 2
        return existing + joint + block
    if begins > 1 or ends > 1:
        raise BlockError(f"{SHOWN} has sodan's block markers more than once. Keep one {BEGIN} … {END} block, then run setup again.")
    start, stop = existing.find(BEGIN), existing.find(END)
    if begins == 0 or stop < start:
        raise BlockError(f"{SHOWN} has {END} but no {BEGIN} before it. Add the missing marker or remove this one, then run setup again.")
    if ends == 0:
        raise BlockError(f"{SHOWN} has {BEGIN} but no {END} after it. Add the missing marker or remove this one, then run setup again.")
    stop += len(END)
    for end_of_line in ("\r\n", "\n"):
        if existing.startswith(end_of_line, stop):
            stop += len(end_of_line)  # the marker's own line end belongs to the block, which brings its own
            break
    return existing[:start] + block + existing[stop:]


def read(path: Path) -> str | None:
    """The file's text with its line ends as they are: Python's default reading would turn CRLF into LF and the write would keep that."""
    if not path.exists():
        return None
    with path.open(encoding="utf-8", newline="") as f:
        return f.read()


def old_block(existing: str | None) -> str:
    if not existing or BEGIN not in existing or END not in existing:
        return ""
    return existing[existing.find(BEGIN) : existing.find(END) + len(END)] + "\n"


def write_in_place(path: Path, text: str) -> None:
    """Replace the file in one step, keeping its mode; through a symbolic link, the file it points at (a dotfiles repository)."""
    target = path.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, fresh = tempfile.mkstemp(dir=target.parent, prefix=".CLAUDE.md.")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:  # on macOS and Linux text mode writes "\r\n" and "\n" as they are
            out.write(text)
        if target.exists():
            shutil.copymode(target, fresh)
        else:
            os.chmod(fresh, 0o644)  # mkstemp makes it 0600; a new CLAUDE.md gets an ordinary file's mode
        os.replace(fresh, target)
    except BaseException:
        Path(fresh).unlink(missing_ok=True)
        raise


class ManagedBlock:
    """sodan's rules for every session, also one that runs no sodan skill, in the user's global CLAUDE.md."""

    name = "managed-block"

    def path(self, ctx: Context) -> Path:
        return ctx.machine.home / ".claude" / "CLAUDE.md"

    def check(self, ctx: Context) -> Change | None:
        path = self.path(ctx)
        existing = read(path)
        block = block_text(ctx.plugin)
        try:
            merged = merge(existing, block)
        except BlockError as e:
            return Change(self.name, f"sodan's block in {SHOWN} is broken; fix it by hand", [str(e)])
        if merged == existing:
            return None
        before = old_block(existing)
        diff = difflib.unified_diff(before.splitlines(), block.splitlines(), lineterm="", n=0)
        details = [f"{line[0]} {line[1:]}".rstrip() for line in diff if line[:1] in "+-" and not line.startswith(("+++", "---"))]
        verb = "Update sodan's block in" if before else "Add sodan's block to"
        return Change(self.name, f"{verb} {SHOWN}; no other line of the file changes", details)

    def apply(self, ctx: Context) -> None:
        path = self.path(ctx)
        existing = read(path)
        try:
            merged = merge(existing, block_text(ctx.plugin))
        except BlockError as e:
            raise StepFailed(str(e)) from e
        if merged != existing:
            write_in_place(path, merged)
