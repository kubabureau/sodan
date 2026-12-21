"""Checks that the code names and paths the glossary quotes still exist, so a rename in code cannot leave CONTEXT.md behind.

Only what is already named in code is checked: a domain word may enter the glossary before the code, by the glossary's own rule.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE_DIRS = ["plugin"]
CONFIG_FILES = ["pyproject.toml"]


def quoted(text: str) -> set[str]:
    return set(re.findall(r"`([^`]+)`", text))


def is_path(token: str) -> bool:
    return "/" in token or re.search(r"\.[a-z]+$", token) is not None


def is_identifier(token: str) -> bool:
    """A class name (CamelCase) or a snake_case or UPPER_CASE name; plain words and values are not checked."""
    return re.fullmatch(r"[A-Z][a-z]+(?:[A-Z][a-z]*)+|[A-Za-z]+(?:_[A-Za-z]+)+", token) is not None


def code_text(root: Path) -> str:
    files = [p for d in CODE_DIRS for p in (root / d).rglob("*") if p.is_file() and p.suffix in {".py", ".md", ".json"}]
    files += [root / f for f in CONFIG_FILES if (root / f).exists()]
    return "\n".join(p.read_text(errors="ignore") for p in files)


def path_exists(root: Path, token: str, code: str) -> bool:
    """A file of the tree, or a file name the code writes at run time."""
    rel = token.rstrip("/")
    return (root / rel).exists() or token in code


def is_stale(token: str, root: Path, code: str) -> bool:
    if token.startswith("~") or "<" in token:
        return False  # Claude Code's own folders, outside the tree, or a template
    if is_path(token):
        return not path_exists(root, token, code)
    if is_identifier(token):
        return re.search(rf"\b{re.escape(token)}\b", code) is None
    return False  # a plain word or value: it may enter the glossary before the code


def stale_names(glossary: str, root: Path) -> list[str]:
    code = code_text(root)
    return [token for token in sorted(quoted(glossary)) if is_stale(token, root, code)]


def test_glossary_names_exist_in_the_tree():
    assert stale_names((ROOT / "CONTEXT.md").read_text(), ROOT) == []


def test_a_renamed_class_or_path_is_caught():
    glossary = "**Decision file**: the reader is `NoSuchReader`, in `scripts/gone.py`."
    assert stale_names(glossary, ROOT) == ["NoSuchReader", "scripts/gone.py"]
