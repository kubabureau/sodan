"""A hook never fails a session: every hook of hooks.json exits 0 and prints nothing, even when a module it imports does not load.

A plugin half-updated or damaged on disk, or a python3 too old to read one of its modules, fails at an import, before any line of
the hook's own work. The tests run each hook in a copy of the plugin's code with one module broken.
"""

import ast
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
HOOKS = sorted(
    Path(hook["command"].strip('"').replace("${CLAUDE_PLUGIN_ROOT}/", "")).as_posix()
    for groups in json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"].values()
    for group in groups
    for hook in group["hooks"]
)
# The plugin's modules each hook imports, by the path under the plugin.
IMPORTS = {
    "hooks/session_start.py": [
        "hooks/sodan_state.py",
        "hooks/base_reader.py",
        "hooks/digest.py",
        "scripts/kbdd_client.py",
        "scripts/decision_notes.py",
        "scripts/deadline_notes.py",
        "scripts/question_store.py",
    ],
    "hooks/session_end.py": ["hooks/sodan_state.py"],
    "hooks/subagent_stop.py": ["hooks/sodan_state.py"],
}
BREAKS = {
    "missing": lambda module: module.unlink(),
    "unreadable": lambda module: module.write_text("def broken(:\n"),  # a SyntaxError, as newer syntax is to an older Python
    "raises": lambda module: module.write_text("raise RuntimeError('this module does not load')\n"),
}
CASES = [(hook, module, how) for hook in sorted(IMPORTS) for module in IMPORTS[hook] for how in BREAKS]


def test_every_hook_of_the_plugin_is_tested_here():
    assert sorted(IMPORTS) == HOOKS


@pytest.mark.parametrize(("hook", "module", "how"), CASES)
def test_a_hook_whose_import_fails_exits_zero_and_prints_nothing(tmp_path, hook, module, how):
    copy = tmp_path / "plugin"
    for folder in ("hooks", "scripts"):
        shutil.copytree(PLUGIN / folder, copy / folder, ignore=shutil.ignore_patterns("__pycache__"))
    BREAKS[how](copy / module)
    data = {"session_id": "S1", "agent_id": "A1", "cwd": str(tmp_path), "transcript_path": str(tmp_path / "log.jsonl")}
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "KBDD_HOME": str(tmp_path / ".kbdd"), "CLAUDE_PLUGIN_DATA": str(tmp_path / "data")}
    out = subprocess.run([sys.executable, str(copy / hook)], input=json.dumps(data), capture_output=True, text=True, env=env)
    assert (out.returncode, out.stdout) == (0, ""), out.stderr


def is_main_block(node: ast.stmt) -> bool:
    return isinstance(node, ast.If) and ast.unparse(node.test) == "__name__ == '__main__'"


def catches_every_error(node: ast.stmt) -> bool:
    """`try: ... except Exception: sys.exit(0)`, the one shape in which a hook may do anything at import."""
    return (
        isinstance(node, ast.Try)
        and len(node.handlers) == 1
        and ast.unparse(node.handlers[0].type) == "Exception"
        and [ast.unparse(line) for line in node.handlers[0].body] == ["sys.exit(0)"]
    )


@pytest.mark.parametrize("hook", HOOKS)
def test_a_hook_does_nothing_at_import_outside_the_guard(hook):
    """Whatever a hook does when it loads, imports included, stands in one `try` that ends the hook with 0; only `import sys`, the
    functions and the last block stand outside it. So a line added at the top of a hook cannot fail a session either."""
    body = ast.parse((PLUGIN / hook).read_text()).body
    assert isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant)  # the docstring
    assert ast.unparse(body[1]) == "import sys"
    assert catches_every_error(body[2]), f"{hook}: the statement after `import sys` is not the guarded imports"
    for node in body[3:-1]:
        assert isinstance(node, ast.FunctionDef), f"{hook}, line {node.lineno}: a statement outside the guard"
    assert is_main_block(body[-1])
