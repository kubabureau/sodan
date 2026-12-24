"""A release names one version everywhere: the top section of CHANGELOG.md, the plugin's manifest and the package.

Claude Code updates an installed plugin only when the manifest's version changes, so a release that forgets the
manifest never reaches the people who installed sodan. Starting a release with its CHANGELOG section turns this red.
"""

import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def changelog_version() -> str:
    match = re.search(r"^## \[(\d+\.\d+\.\d+)\]", (ROOT / "CHANGELOG.md").read_text(), re.MULTILINE)
    assert match, "CHANGELOG.md has no release section"
    return match.group(1)


def test_the_plugin_manifest_names_the_released_version():
    manifest = json.loads((ROOT / "plugin" / ".claude-plugin" / "plugin.json").read_text())
    assert manifest["version"] == changelog_version()


def test_the_package_names_the_released_version():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert project["version"] == changelog_version()
