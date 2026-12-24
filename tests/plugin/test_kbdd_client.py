"""The kbdd client reads kbdd's answers in both shapes: the bare text of older kbdd, and structuredContent of the MCP contract."""

import json
import sys
from pathlib import Path

import pytest
from kbdd_client import KbddClient, KbddToolError

FAKE = Path(__file__).parent / "fixtures" / "fake_kbdd.py"
SHAPES = ["", "structured"]  # "" is older kbdd: bare text, no structuredContent

BASES = [{"name": "b", "declares": "b", "root": "/tmp/b"}]
NOTES = [{"path": "kb/one.md", "type": "adr", "status": "accepted", "title": "Решение"}]
NOTE = "# Обо мне\n\nЭта база — моя личная запись.\n"
VOCABULARY = {"types": [{"id": "adr", "label": "Решения"}], "default": "adr", "strict": True, "required": []}


@pytest.fixture
def fake(tmp_path, monkeypatch):
    data_file = tmp_path / "fake-kbdd.json"
    data_file.write_text(json.dumps({"bases": BASES, "notes": {"b": NOTES}, "vocabulary": {"b": VOCABULARY}, "note": {"b": {"README.md": NOTE}}}))
    monkeypatch.setenv("FAKE_KBDD_DATA", str(data_file))

    def client(shape: str = "", mode: str = "") -> KbddClient:
        monkeypatch.setenv("FAKE_KBDD_SHAPE", shape)
        monkeypatch.setenv("FAKE_KBDD_MODE", mode)
        return KbddClient(command=(sys.executable, str(FAKE)))

    return client


@pytest.mark.parametrize("shape", SHAPES)
def test_bases_comes_wrapped_in_either_shape(fake, shape):
    with fake(shape) as kbdd:
        assert kbdd.call("bases") == {"bases": BASES}


@pytest.mark.parametrize("shape", SHAPES)
def test_notes_comes_wrapped_in_either_shape(fake, shape):
    with fake(shape) as kbdd:
        assert kbdd.call("notes", base="b") == {"notes": NOTES}


@pytest.mark.parametrize("shape", SHAPES)
def test_vocabulary_is_the_same_object_in_either_shape(fake, shape):
    with fake(shape) as kbdd:
        assert kbdd.call("vocabulary", base="b") == VOCABULARY


def test_structured_content_wins_over_the_text(fake):
    with fake("split") as kbdd:
        assert kbdd.call("bases") == {"bases": BASES}


@pytest.mark.parametrize("shape", SHAPES)
def test_a_refusal_still_raises_with_its_text(fake, shape):
    with fake(shape, mode="error") as kbdd, pytest.raises(KbddToolError, match="kb/one.md"):
        kbdd.call("notes", base="b")


@pytest.mark.parametrize("shape", SHAPES)
def test_non_ascii_titles_survive(fake, shape):
    with fake(shape) as kbdd:
        assert kbdd.call("notes", base="b")["notes"][0]["title"] == "Решение"


def test_an_explicit_command_gets_the_environment_additions(fake, monkeypatch, tmp_path):
    """Setup starts kbdd with a PATH that puts sodan's own Node first; the additions reach the process, over this one's environment."""
    data = tmp_path / "other.json"
    data.write_text(json.dumps({"bases": [{"name": "other"}], "notes": {}, "vocabulary": {}}))
    fake("structured")  # sets the shape; the data file below is passed only through `env`
    with KbddClient(command=(sys.executable, str(FAKE)), env={"FAKE_KBDD_DATA": str(data)}) as kbdd:
        assert kbdd.call("bases") == {"bases": [{"name": "other"}]}


def test_the_server_version_is_what_kbdd_said_in_its_handshake(fake):
    """Setup reads it when kbdd's launcher is a wrapper with no package.json above it."""
    with fake() as kbdd:
        assert kbdd.server_version == "0"


@pytest.mark.parametrize("shape", SHAPES)
def test_a_note_comes_as_its_text(fake, shape):
    """kbdd answers `note` with the note as it is on disk, which is not JSON: a README with no front matter would break a client that parses it."""
    with fake(shape) as kbdd:
        assert kbdd.call("note", base="b", path="README.md") == {"text": NOTE}
