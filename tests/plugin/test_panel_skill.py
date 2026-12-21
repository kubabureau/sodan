"""Rules of the panel skill whose loss would put the user's words where they should not be."""

from pathlib import Path

SKILL = (Path(__file__).resolve().parents[2] / "plugin" / "skills" / "panel" / "SKILL.md").read_text()


def opening_step() -> str:
    start = SKILL.index("## 3. Open the sitting")
    return SKILL[start : SKILL.index("\n2. ", start)]


def test_a_sitting_never_goes_to_a_public_base_without_asking():
    """conductor.md holds the user's calls and words; a published base would publish them."""
    step = opening_step()
    assert "not public" in step
    assert "ask the user" in step.lower()
