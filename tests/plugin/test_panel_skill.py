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


def test_the_conductor_is_told_how_to_tell_a_public_base():
    """ "Not public" alone is no check a conductor can run. kbdd declares no base public, so the step tells by the base's git remote,
    and asks the user whenever that gives no plain answer."""
    step = opening_step()
    assert "`git -C <root> remote`" in step  # no remote: the base is on this computer only
    assert "`gh repo view --json visibility -q .visibility`" in step
    assert "`PUBLIC`" in step
    asks = step[step.index("ask the user") - 300 :]
    for case in ("`PUBLIC`", "gives no answer", "no base is clear"):
        assert case in asks, case
