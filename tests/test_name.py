"""The product's name is written `sodan`, in lowercase, wherever a person or an agent reads it: one spelling is one name to search for."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The folder ~/Documents/Sodan keeps its capital: users already have it, and on Linux another case is another folder.
NAME = re.compile(r'(?<!/)(?<!/ ")\bSodan\b(?!/)')


def test_the_name_is_lowercase_everywhere_but_in_the_folder_and_past_releases():
    tracked = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\0")
    found = []
    for name in filter(None, tracked):
        path = ROOT / name
        if path == Path(__file__).resolve() or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if name == "CHANGELOG.md":
            text = text.split("\n## [0.5.0]")[0]  # what a past release said stays as it was written
        found += [f"{name}:{i}: {line.strip()[:100]}" for i, line in enumerate(text.splitlines(), 1) if NAME.search(line)]
    assert found == []
