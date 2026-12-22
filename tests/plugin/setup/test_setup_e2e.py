"""The whole setup on a fresh home folder with this machine's real kbdd: apply, then a second plan says "Sodan is set up".

It needs what the steps cannot fake here: git, a Node fit for kbdd, and kbdd at the pin on PATH; without them it is skipped.
The home folder is tmp_path and KBDD_HOME a temporary folder (conftest.py), so the real home and the real registry stay untouched.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
import setup
from setup_machine import Machine

pytestmark = pytest.mark.skipif(shutil.which("kbdd") is None, reason="needs kbdd on PATH")


def test_apply_then_plan_says_sodan_is_set_up(tmp_path, capsys):
    home = tmp_path / "home"
    home.mkdir()
    machine = Machine(home)
    if setup.main(["plan", "--json"], machine=machine) != 0:
        pytest.skip("setup cannot check this machine")
    planned = {change["step"] for change in json.loads(capsys.readouterr().out)}
    if planned - {"system-base", "starter-base", "managed-block"}:
        pytest.skip(f"this machine needs more than the bases and the block: {sorted(planned)}")

    assert setup.main(["apply", "--language", "ru"], machine=machine) == 0, capsys.readouterr().out
    capsys.readouterr()
    assert setup.main(["plan"], machine=machine) == 0
    assert capsys.readouterr().out.strip() == "Sodan is set up"

    bases = {b["name"]: b for b in json.loads(subprocess.run(["kbdd", "bases", "--json"], capture_output=True, text=True).stdout)["bases"]}
    assert bases["sodan"]["read_only"] is True and "me" in bases
    # The fresh home has no Documents folder, as a Linux server's, so the base's default folder is straight in the home.
    assert "language: ru" in (home / "Sodan" / "me" / ".kbdd" / "data" / "base.yaml").read_text()
    assert "<!-- advisor:begin -->" in (home / ".claude" / "CLAUDE.md").read_text()
    assert Path(bases["sodan"]["root"]).resolve() == (home / ".sodan" / "base").resolve()
