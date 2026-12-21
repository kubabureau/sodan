"""Every dependency of the project has a line in docs/architecture.md that says why it is there."""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def dependencies() -> list[str]:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    names = project["project"].get("dependencies", []) + project.get("dependency-groups", {}).get("dev", [])
    return [re.split(r"[<>=!~ \[]", name, maxsplit=1)[0] for name in names]


def test_every_dependency_has_its_reason_in_the_architecture_document():
    text = (ROOT / "docs" / "architecture.md").read_text()
    assert "## Dependencies" in text
    section = text[text.index("## Dependencies") :]
    missing = [name for name in dependencies() if f"`{name}`" not in section]
    assert not missing, f"no line in docs/architecture.md, Dependencies, for {missing}"
