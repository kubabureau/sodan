"""setup.py on a python3 older than the plugin's floor (3.9): it stops at its first lines with a plain message, before any other import.

No old Python is installed for these tests. The script runs on this Python with `sys.version_info` replaced, and every module of the
plugin fails on import, as it would on a Python that cannot read it; so the guard must come before all of them.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "plugin" / "scripts"
SETUP = SCRIPTS / "setup.py"

# Runs setup.py as the main script with a Python version of the test's choice; importing a module of the plugin fails.
RUNNER = """
import runpy, sys
from pathlib import Path

version, script, *argv = sys.argv[1:]
sys.version_info = tuple(int(part) for part in version.split(".")) + ("final", 0)

class Poison:
    names = {path.stem for path in Path(script).parent.glob("*.py")}

    def find_spec(self, name, path=None, target=None):
        if name in self.names:
            raise ImportError("setup.py went on to import " + name)

sys.meta_path.insert(0, Poison())
sys.argv = [script, *argv]
sys.path.insert(0, str(Path(script).parent))  # as `python3 setup.py` has it
runpy.run_path(script, run_name="__main__")
"""


def run_on(version: str, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-c", RUNNER, version, str(SETUP), *argv], capture_output=True, text=True)


@pytest.mark.parametrize("version", ["3.8.10", "3.7.3", "3.6.8"])
def test_an_old_python_is_refused_with_what_to_do(version):
    """3.8 is the python3 of Ubuntu 20.04, 3.6 of RHEL 8. The message names the version found, the one needed and the user's step."""
    result = run_on(version, "plan", "--json")
    assert result.returncode == 1
    assert result.stdout == ""  # nothing that a reader of `plan --json` could take for a plan
    assert "Traceback" not in result.stderr, result.stderr
    assert f"this computer's python3 is Python {version}" in result.stderr
    assert "sodan needs Python 3.9 or newer" in result.stderr
    assert "`python3 --version`" in result.stderr and "run setup again" in result.stderr


def test_the_floor_itself_is_not_refused():
    """Python 3.9.0 passes the guard: the script goes on to its imports, where the test stops it. That the whole script runs on a
    real 3.9 is the business of the plugin's run on 3.9 and of test_shebang.py."""
    result = run_on("3.9.0", "--help")
    assert "sodan needs Python" not in result.stderr
    assert "setup.py went on to import setup_bases" in result.stderr


def test_nothing_comes_before_the_guard_but_the_docstring_and_sys():
    """A Python older than 3.7 fails at `from __future__ import annotations`, which must be a file's first statement, and 3.6 has no
    `dataclasses`. So the guard stands before every other statement, and setup.py itself has no future import."""
    body = ast.parse(SETUP.read_text()).body
    assert isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant)  # the docstring
    assert ast.unparse(body[1]) == "import sys"
    assert isinstance(body[2], ast.If) and ast.unparse(body[2].test) == "sys.version_info < (3, 9)"


def test_setup_parses_on_an_old_python():
    """The guard runs only if the whole file parses. `feature_version` goes no lower than 3.7 on a current Python and does not know
    every newer construct; it refuses the common ones (`:=`, positional-only parameters, `match`)."""
    ast.parse(SETUP.read_text(), feature_version=(3, 7))
