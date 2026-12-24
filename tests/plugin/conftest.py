"""Shared fixtures for the sodan plugin's tests: a home and data folders in tmp_path, and the plugin's modules on sys.path."""

import sys
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
sys.path.insert(0, str(PLUGIN / "hooks"))
sys.path.insert(0, str(PLUGIN / "scripts"))

import sodan_state  # noqa: E402


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """Every test gets a home of its own, so the real ~/.sodan and ~/.claude are never read or written."""
    folder = tmp_path / "user-home"
    folder.mkdir()
    monkeypatch.setenv("HOME", str(folder))
    monkeypatch.delenv("CLAUDE_PLUGIN_DATA", raising=False)
    monkeypatch.setattr(sodan_state, "_given_data_dir", None)
    return folder


@pytest.fixture
def sodan_data(home):
    """sodan's own folder, where the session files live; not made here, because the hooks make it."""
    return home / ".sodan"


@pytest.fixture
def plugin_data(tmp_path, monkeypatch):
    """The folder Claude Code keeps for the plugin, where the session files lived up to 0.3.0."""
    data = tmp_path / "plugin-data"
    data.mkdir()
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(data))
    return data


@pytest.fixture(autouse=True)
def kbdd_home(tmp_path, monkeypatch):
    """Every test that runs kbdd gets a machine folder of its own, so the real registry in ~/.kbdd is never read or written."""
    home = tmp_path / "kbdd-home"
    home.mkdir()
    monkeypatch.setenv("KBDD_HOME", str(home))
    return home
