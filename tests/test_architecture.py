"""Checks that docs/architecture.md leaves no part of the repository out: every top-level folder git tracks, and the repository's own base.

The document is the map a contributor reads first; a folder it does not name is a part of the project with no stated purpose.
"""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCUMENT = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")


def tracked_folders() -> list[str]:
    try:
        listed = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True, check=True).stdout
    except OSError, subprocess.CalledProcessError:
        pytest.skip("not a git checkout")
    return sorted({line.split("/", 1)[0] for line in listed.splitlines() if "/" in line})


def test_every_top_level_folder_is_named():
    folders = tracked_folders()
    assert "plugin" in folders and "evals" in folders  # the list is read from git, so an empty answer must not pass
    missing = [folder for folder in folders if f"`{folder}/" not in DOCUMENT]
    assert missing == [], f"docs/architecture.md names no path under {missing}"


def test_the_repositorys_own_base_is_named():
    """The repository is a kbdd base too, apart from the two bases the plugin ships; the document says which one it is."""
    name = re.search(r"^name: (\S+)$", (ROOT / ".kbdd" / "data" / "base.yaml").read_text(), re.MULTILINE)[1]
    assert f"`{name}`" in DOCUMENT


def test_the_evals_have_a_part_of_their_own():
    """A mention in passing is not a description: the document says what `evals/` is for and what starts a run."""
    part = re.search(r"^\*\*`evals/`.*$", DOCUMENT, re.MULTILINE)
    assert part, "docs/architecture.md has no paragraph that opens with `evals/`"
    for fact in ("`prepare.py`", "`persona.py`", "`kbdd_call.py`", "`checklist.md`", "no test and no CI job starts"):
        assert fact in part[0], fact
