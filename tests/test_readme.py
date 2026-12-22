"""Checks what the README tells a new reader against the code: its opening line, the places setup changes, and how to undo them.

A reader decides from the README whether to let setup change the computer, and removes Sodan by its steps. So a place or a marker
that moves in the setup code must move in the README in the same change.
"""

import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugin" / "scripts"))
sys.path.insert(0, str(ROOT / "plugin" / "hooks"))

import kbdd_command  # noqa: E402
import setup_bases  # noqa: E402
import setup_block  # noqa: E402
import sodan_state  # noqa: E402

HOME = Path("~")


def readme() -> str:
    return (ROOT / "README.md").read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    """The text of one `## heading` section, up to the next heading of the same level."""
    match = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    assert match, f"README.md has no section {heading!r}"
    return match[1]


def setup_places() -> dict[str, str]:
    """What setup writes on the user's computer, each place as the setup code names it."""
    machine = SimpleNamespace(home=HOME)
    return {
        "Sodan's own Node": str(kbdd_command.sodan_bin(HOME).parent),
        "Sodan's own kbdd": str(kbdd_command.sodan_prefix(HOME)),
        "Sodan's base": str(setup_bases.SystemBase().copy(SimpleNamespace(machine=machine))),
        "the file of the managed block": setup_block.SHOWN,
    }


def test_the_readme_opens_with_the_manifests_description():
    manifest = json.loads((ROOT / "plugin" / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    prose = [line for line in readme().splitlines() if line and not line.startswith(("#", "[!["))]
    assert prose[0] == manifest["description"], "one description of Sodan: the README's first line of prose is the manifest's"


def test_the_readme_names_every_place_setup_changes():
    touched = section(readme(), "What it touches")
    missing = [what for what, place in setup_places().items() if f"`{place}`" not in touched]
    assert not missing, f"README.md, What it touches, does not name {missing}"


def test_the_readme_tells_how_to_undo_what_setup_changes():
    removal = section(readme(), "Remove Sodan")
    sodan_folder = str(Path(setup_places()["Sodan's base"]).parent)  # ~/.sodan, which holds everything setup installs
    steps = {
        "the block's first marker": setup_block.BEGIN,
        "the block's last marker": setup_block.END,
        "the file of the managed block": setup_block.SHOWN,
        "disconnecting Sodan's base": f"kbdd disconnect {setup_bases.SYSTEM}",
        "removing Sodan's folder": f"rm -rf {sodan_folder}",
    }
    missing = [what for what, text in steps.items() if text not in removal]
    assert not missing, f"README.md, Remove Sodan, does not tell {missing}"


def test_the_readme_names_the_session_files_and_warns_before_their_removal(monkeypatch, tmp_path):
    """`rm -rf ~/.sodan` deletes the decisions not yet written, so the steps to remove Sodan name them before it."""
    monkeypatch.setattr(sodan_state, "_given_data_dir", None)
    monkeypatch.setenv("HOME", str(tmp_path))
    sessions = f"`~/{(sodan_state.data_dir() / 'sessions').relative_to(tmp_path)}`"
    assert sessions in section(readme(), "What it touches")
    removal = section(readme(), "Remove Sodan")
    before = removal[: removal.index("rm -rf ~/.sodan")]
    assert sessions in before and "/sodan:wrap-up" in before
