"""Checks the sodan plugin's files are where Claude Code looks for them, with the names the plan fixes."""

import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugin"


def test_plugin_manifest_and_no_marketplace_here():
    """The marketplace is kubabureau/claude-plugins; a second catalog named kubabureau here would clash with it."""
    manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
    assert manifest["name"] == "sodan"
    # The version itself is checked by tests/test_release.py, against pyproject and the changelog.
    assert not (ROOT / ".claude-plugin" / "marketplace.json").exists()


def frontmatter(path: Path) -> dict:
    """Parse the block with a strict YAML parser: Claude Code forgives some errors that GitHub and other readers do not."""
    text = path.read_text()
    assert text.startswith("---\n"), f"{path} has no frontmatter"
    fields = yaml.safe_load(text.split("---\n")[1])
    assert isinstance(fields, dict), f"{path}: the frontmatter is not a mapping"
    return fields


def test_skills_have_name_and_description():
    skills = sorted((PLUGIN / "skills").glob("*/SKILL.md"))
    assert skills, "the plugin has no skills"
    for skill in skills:
        fields = frontmatter(skill)
        assert fields.get("name") == skill.parent.name
        assert 0 < len(fields.get("description", "")) < 1024


ROLES = ["facts", "record", "opponent", "reader", "consistency", "judge"]


def test_panel_role_files_start_without_claude_md_and_name_their_tools():
    for role in ROLES:
        fields = frontmatter(PLUGIN / "agents" / f"panel-{role}.md")
        assert fields.get("name") == f"panel-{role}"
        assert fields.get("omitClaudeMd") is True
        assert fields.get("tools")
        assert fields.get("model") == ("inherit" if role == "judge" else "sonnet")


def test_a_role_told_to_write_the_stream_has_bash():
    """A role file that tells the role to run stream.py must give it Bash: without it the stream cannot tell a normal end from a crash."""
    for role in ROLES:
        path = PLUGIN / "agents" / f"panel-{role}.md"
        tools = [t.strip() for t in frontmatter(path)["tools"].split(",")]
        if "stream.py" in path.read_text():
            assert "Bash" in tools, f"panel-{role} is told to run stream.py but has no Bash"


# Entry points only: sodan_state.py is a library the hooks import, not a script anyone runs.
SCRIPTS = sorted(p for d in ("hooks", "scripts") for p in (PLUGIN / d).glob("*.py") if "__main__" in p.read_text())


def test_scripts_run_themselves():
    """How to run Python is the user's choice: each script starts itself with whatever python3 the PATH gives."""
    for script in SCRIPTS:
        assert script.read_text().startswith("#!/usr/bin/env python3\n"), f"{script.name} has no python3 shebang"
        assert script.stat().st_mode & 0o111, f"{script.name} is not executable"


def test_the_plugin_names_no_python_runner():
    """Hooks, rules, skills and role files call a script directly; none of them names uv."""
    files = [PLUGIN / "hooks" / "hooks.json", *PLUGIN.rglob("*.md")]
    offenders = [f"{f.relative_to(PLUGIN)}:{n}" for f in files for n, line in enumerate(f.read_text().splitlines(), 1) if "uv run" in line]
    assert offenders == []


def test_the_plugin_declares_kbdd_as_a_local_mcp_server():
    """Every session with sodan reaches the bases, whether or not its project configured kbdd.

    The server is the plugin's launcher, which finds kbdd on PATH or under ~/.sodan/runtime, where setup may have installed it."""
    servers = json.loads((PLUGIN / ".mcp.json").read_text())["mcpServers"]
    assert servers["kbdd"] == {"type": "stdio", "command": "${CLAUDE_PLUGIN_ROOT}/scripts/kbdd_mcp.py", "args": []}


KBDD_PREFIXES = ("mcp__kbdd__", "mcp__plugin_sodan_kbdd__")


def test_a_role_that_names_a_kbdd_tool_names_it_under_both_prefixes():
    """Claude Code names the plugin's own kbdd server's tools mcp__plugin_sodan_kbdd__*, and a project's own server's mcp__kbdd__*."""
    for role in ROLES:
        tools = {t.strip() for t in frontmatter(PLUGIN / "agents" / f"panel-{role}.md")["tools"].split(",")}
        kbdd_tools = {t.removeprefix(p) for t in tools for p in KBDD_PREFIXES if t.startswith(p)}
        for name in kbdd_tools:
            assert {p + name for p in KBDD_PREFIXES} <= tools, f"panel-{role} names kbdd's {name} under one prefix only"


def test_the_plugin_cites_no_numbered_adr():
    """sodan's ADRs are named by date and subject, so a number is another project's ADR, which a reader of this repository cannot
    look up from here: a comment says its reason in words."""
    files = [p for p in PLUGIN.rglob("*") if p.is_file() and p.suffix in {".py", ".md", ".yaml", ".json"}]
    offenders = [f"{f.relative_to(PLUGIN)}:{n}" for f in files for n, line in enumerate(f.read_text().splitlines(), 1) if re.search(r"ADR-\d", line)]
    assert offenders == []
