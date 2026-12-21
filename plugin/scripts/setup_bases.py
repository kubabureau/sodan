"""Setup's two base steps: Sodan's system base, copied to ~/.sodan/base and connected read-only as `sodan`, and the user's starter base.

The system base is Sodan's: an update replaces the copy whole, so it never meets an edit, and kbdd refuses every write into it. The
starter base is the user's: it is made from the template only when no base the user can write into declares the type `decision`,
and setup never writes into a folder that holds anything. Both steps read what is connected through kbdd's contract (the MCP tools
`bases`, and `vocabulary` for a base's types), never through kbdd's registry files.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import contextlib
import fnmatch
import json
import shutil
import subprocess
from pathlib import Path

import starter_base
from kbdd_client import KbddToolError, KbddUnavailable
from setup_model import Change, Context, StepFailed

SYSTEM = "sodan"  # the name the system base declares and is connected under
DECISION = "decision"  # the type whose presence in a writable base means the user has a place for decisions
FINDER = starter_base.FINDER  # macOS Finder writes it into any folder it shows; never Sodan's or the user's content
COMMIT = "Sodan: the starter base"
FALLBACK_AUTHOR = ["-c", "user.name=Sodan", "-c", "user.email=sodan@localhost"]


def shown(ctx: Context, path: Path) -> str:
    """A path as the user reads it in the plan: under the home folder, with `~`."""
    try:
        return "~/" + str(path.relative_to(ctx.machine.home))
    except ValueError:
        return str(path)


def kbdd(ctx: Context, *args: str) -> subprocess.CompletedProcess:
    """Run kbdd; a refusal becomes the step's failure with kbdd's own words."""
    try:
        answer = ctx.run_kbdd(list(args))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise StepFailed(f"kbdd {args[0]} did not run ({e}). Run setup again.") from e
    if answer.returncode != 0:
        said = (answer.stderr + answer.stdout).strip() or "no message"
        raise StepFailed(f"kbdd {' '.join(args)} failed: {said}")
    return answer


def connected(ctx: Context) -> list[dict]:
    """What kbdd has connected on this machine, each with `name`, `root` and, since kbdd 0.5.0, `read_only`.

    Through the MCP tool `bases`, not `kbdd bases --json`, which came only with 0.5.0: the plan reads the registry with an older kbdd
    too, before its update, so a base the user already has is not planned again.
    """
    try:
        with ctx.machine.open_mcp([*ctx.kbdd, "mcp"], env=ctx.kbdd_env or None) as mcp:
            return mcp.call("bases")["bases"]
    except (KbddUnavailable, KbddToolError) as e:
        raise StepFailed(f"kbdd did not say which bases are connected ({e}). Run setup again.") from e


# The system base


def build_output(source: Path):
    """What a base's `.kbdd/.gitignore` says git does not keep: the pages kbdd builds, never part of the base itself."""
    # Reads kbdd's internals (.kbdd/.gitignore), not its contract: accepted until kbdd says what it builds, and `kbdd check` still runs.
    ignore = source / ".kbdd" / ".gitignore"
    lines = ignore.read_text().splitlines() if ignore.is_file() else []
    patterns = [line.strip().lstrip("/") for line in lines if line.strip() and not line.startswith("#")]
    return lambda relative: relative.startswith(".kbdd/") and any(fnmatch.fnmatch(relative[len(".kbdd/") :], p) for p in patterns)


def files(root: Path, skipped) -> dict[str, bytes]:
    found = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if path.is_file() and path.name != FINDER and not skipped(relative):
            found[relative] = path.read_bytes()
    return found


def differences(source: Path, copy: Path) -> list[str]:
    """The files in which the copy is not the plugin's base, one line each, for the plan."""
    skipped = build_output(source)
    want, have = files(source, skipped), files(copy, skipped)
    lines = [f"{p}: new in Sodan's base" for p in want if p not in have]
    lines += [f"{p}: changed" for p in want if p in have and want[p] != have[p]]
    lines += [f"{p}: not in Sodan's base, removed" for p in have if p not in want]
    return lines


def replace_copy(source: Path, copy: Path) -> None:
    """Put a fresh copy in place of the old one: the new copy is made beside it first, so a failure leaves the old one whole."""
    skipped = build_output(source)
    fresh, old = copy.with_name(copy.name + ".new"), copy.with_name(copy.name + ".old")
    for leftover in (fresh, old):
        shutil.rmtree(leftover, ignore_errors=True)  # from a run that stopped halfway

    def ignore(folder: str, names: list[str]) -> set[str]:
        here = Path(folder).relative_to(source).as_posix()
        return {n for n in names if n == FINDER or skipped(f"{here}/{n}" if here != "." else n)}

    shutil.copytree(source, fresh, ignore=ignore)
    if copy.exists():
        copy.rename(old)
    fresh.rename(copy)
    shutil.rmtree(old, ignore_errors=True)


class SystemBase:
    """Sodan's base in ~/.sodan/base, the same as the plugin's, connected read-only as `sodan` and checked."""

    name = "system-base"

    def copy(self, ctx: Context) -> Path:
        return ctx.machine.home / ".sodan" / "base"

    def connection(self, ctx: Context) -> str:
        """`unknown` before kbdd is installed; `absent`, `read-only` or `read-write` at the copy; or the folder of another `sodan`."""
        if ctx.kbdd is None:
            return "unknown"
        for base in connected(ctx):
            if base["name"] == SYSTEM:
                if Path(base["root"]).resolve() != self.copy(ctx).resolve():
                    return base["root"]
                return "read-only" if base.get("read_only") else "read-write"
        return "absent"

    def elsewhere(self, root: str) -> str:
        return (
            f"A base named sodan is already connected, from {root}, so Sodan cannot connect its own base under that name. "
            "If it is an old copy of Sodan's base, disconnect it (kbdd disconnect sodan) and run setup again; "
            "if it is a base of your own, connect it under another name."
        )

    def check(self, ctx: Context) -> Change | None:
        copy = self.copy(ctx)
        state = self.connection(ctx)
        if state not in ("unknown", "absent", "read-only", "read-write"):
            summary = f"A base named sodan is already connected from {state}; Sodan's base cannot be connected"
            return Change(self.name, summary, [self.elsewhere(state)])
        made = copy.exists()
        changed = differences(ctx.plugin / "base", copy) if made else []
        connect = {
            "unknown": "connect it read-only as sodan",
            "absent": "connect it read-only as sodan",
            "read-write": "connect it again read-only (it is connected so that it can be written into)",
        }.get(state)
        if made and not changed and connect is None:
            return None
        if not made:
            summary = f"Copy Sodan's base to {shown(ctx, copy)} and {connect}"
            details = ["Sodan's rules and the decision type. You and your agent read it; Sodan's updates replace it; nothing writes into it."]
        elif changed:
            summary = f"Refresh Sodan's base in {shown(ctx, copy)}" + (f" and {connect}" if connect else "")
            details = [
                *changed,
                "The copy is Sodan's: an update replaces it whole, and an edit made in it is lost. Your own notes belong in your own base.",
            ]
        else:
            summary = f"Sodan's base in {shown(ctx, copy)}: {connect}"
            details = []
        return Change(self.name, summary, details)

    def apply(self, ctx: Context) -> None:
        copy = self.copy(ctx)
        state = self.connection(ctx)
        if state not in ("absent", "read-only", "read-write"):
            raise StepFailed(self.elsewhere(state))
        if not copy.exists() or differences(ctx.plugin / "base", copy):
            # No `kbdd build` here: the plugin's base ships built and passes `kbdd check` in the repository's tests, kbdd builds no
            # page since ADR-0038, and kbdd refuses to build a base connected read-only. `kbdd check` below proves the copy is fresh.
            replace_copy(ctx.plugin / "base", copy)
        if state == "read-write":
            kbdd(ctx, "disconnect", SYSTEM)  # only this copy, connected by an earlier Sodan or by hand: a mode is changed by reconnecting
        if state != "read-only":
            kbdd(ctx, "connect", str(copy), "--read-only", "--as", SYSTEM)
        kbdd(ctx, "check", SYSTEM)


# The starter base


class StarterBase:
    """The user's own base, made from the plugin's template in the user's folder and language, when the user has none for decisions."""

    name = "starter-base"

    def holder(self, ctx: Context, bases: list[dict]) -> str | None:
        """The first base the user can write into that declares the decision type; a read-only base is no place for the user's own."""
        try:
            with ctx.machine.open_mcp([*ctx.kbdd, "mcp"], env=ctx.kbdd_env or None) as mcp:
                for base in bases:
                    if base.get("read_only"):
                        continue
                    try:
                        vocabulary = mcp.call("vocabulary", base=base["name"])
                    except KbddToolError:
                        continue  # a base kbdd cannot read, such as one whose folder is gone, declares nothing
                    if any(t.get("id") == DECISION for t in vocabulary.get("types", [])):
                        return base["name"]
        except KbddUnavailable as e:
            raise StepFailed(f"kbdd's server did not answer ({e}). Run setup again.") from e
        return None

    def problems(self, ctx: Context, bases: list[dict] | None) -> list[str]:
        """What stops the base from being made as the user answered; each line says what to choose instead."""
        answers = ctx.answers
        folder = answers.starter_folder
        found = []
        if folder.exists() and (not folder.is_dir() or any(child.name != FINDER for child in folder.iterdir())):
            found.append(f"The folder {shown(ctx, folder)} is not empty; Sodan writes only into a new or empty folder. Choose another folder.")
        if bases is not None and any(b["name"] == answers.starter_name for b in bases):
            found.append(f"A base named {answers.starter_name} is already connected. Choose another name.")
        try:
            starter_base.check_answers(ctx.plugin / "starter", answers.starter_name, answers.language, self.words(ctx))
        except (ValueError, OSError) as e:
            found.append(f"The answers do not make a base: {e}.")
        return found

    def words(self, ctx: Context) -> dict | None:
        path = ctx.answers.words
        return json.loads(path.read_text(encoding="utf-8")) if path else None

    def check(self, ctx: Context) -> Change | None:
        bases = None
        if ctx.kbdd is not None:
            bases = connected(ctx)
            if self.holder(ctx, bases):
                return None
        answers = ctx.answers
        problems = self.problems(ctx, bases)
        if problems:
            return Change(self.name, "Your own base cannot be made with these answers", problems)
        return Change(
            self.name,
            f"Make your own base, {answers.starter_name}, in {shown(ctx, answers.starter_folder)}",
            [
                f"Language of your notes: {answers.language}.",
                "It holds your profile and your decisions. It is yours: no update of Sodan touches it.",
                f"Sodan makes it a git repository with a first commit and connects it as {answers.starter_name}.",
            ],
        )

    def apply(self, ctx: Context) -> None:
        bases = connected(ctx)
        if self.holder(ctx, bases):
            return
        problems = self.problems(ctx, bases)
        if problems:
            raise StepFailed(" ".join(problems))
        answers = ctx.answers
        folder = answers.starter_folder
        existed = folder.exists()
        joined = False
        try:
            starter_base.make_starter(ctx.plugin / "starter", folder, answers.starter_name, answers.language, self.words(ctx))
            self.git(ctx, folder, "init", "-q")
            # No `kbdd build`: it writes only the drawings and measures a base declares, the template declares none, and kbdd builds
            # no page since its ADR-0038. If the template ever gets one, `kbdd check` below goes red and the step takes the base back.
            self.git(ctx, folder, "add", "-A", "--", ".", f":(exclude){FINDER}")  # Finder's file, if the folder had one, is not the user's note
            has_email = self.run_git(ctx, folder, "config", "user.email")
            author = [] if has_email.returncode == 0 and has_email.stdout.strip() else FALLBACK_AUTHOR
            self.git(ctx, folder, *author, "commit", "-q", "-m", COMMIT)
            kbdd(ctx, "connect", str(folder), "--as", answers.starter_name)
            joined = True
            kbdd(ctx, "check", answers.starter_name)
        except BaseException as e:
            self.undo(ctx, folder, existed, joined)
            if isinstance(e, StepFailed):
                raise StepFailed(f"{e} Nothing was left behind; run setup again.") from e
            if isinstance(e, (ValueError, OSError)):
                raise StepFailed(f"Your base could not be made: {e}. Nothing was left behind; run setup again.") from e
            raise

    def undo(self, ctx: Context, folder: Path, existed: bool, joined: bool) -> None:
        """Take back what this apply made: the folder's whole content but Finder's file, because it refuses a folder that holds more."""
        if joined:
            with contextlib.suppress(OSError, subprocess.TimeoutExpired, StepFailed):
                ctx.run_kbdd(["disconnect", ctx.answers.starter_name])
        if not existed:
            shutil.rmtree(folder, ignore_errors=True)
        elif folder.is_dir():
            for child in folder.iterdir():
                if child.name == FINDER:
                    continue  # Finder's, there before the step began
                shutil.rmtree(child) if child.is_dir() and not child.is_symlink() else child.unlink()

    def run_git(self, ctx: Context, folder: Path, *args: str) -> subprocess.CompletedProcess:
        try:
            return ctx.machine.run(["git", "-C", str(folder), *args], timeout=60)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise StepFailed(f"git did not run ({e}). Install the Command Line Tools, then run setup again.") from e

    def git(self, ctx: Context, folder: Path, *args: str) -> None:
        answer = self.run_git(ctx, folder, *args)
        if answer.returncode != 0:
            said = (answer.stderr + answer.stdout).strip() or "no message"
            command = next(a for a in args if not a.startswith("-") and "=" not in a)  # `commit`, not the fallback author before it
            raise StepFailed(f"git {command} failed in {shown(ctx, folder)}: {said}.")
