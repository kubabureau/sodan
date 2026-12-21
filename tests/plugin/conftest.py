"""Shared fixtures for the sodan plugin's tests: the plugin's data folder in tmp_path, and its modules on sys.path."""

import sys
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
sys.path.insert(0, str(PLUGIN / "hooks"))
sys.path.insert(0, str(PLUGIN / "scripts"))


@pytest.fixture
def plugin_data(tmp_path, monkeypatch):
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
