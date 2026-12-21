"""A fake of setup_machine.Machine for setup's tests: programs, process answers and downloads are set up front, and every call is recorded.

Nothing here starts a real process or opens the network; the home folder is the test's tmp_path.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path


def done(args: list | None = None, returncode: int = 0, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(args or [], returncode, stdout, stderr)


class FakeMachine:
    def __init__(self, home: Path, system: tuple[str, str] = ("Darwin", "arm64")) -> None:
        self.home = home
        self.system = system
        self.programs: dict[str, str] = {}  # name -> the path `which` gives
        self.files: dict[str, bytes] = {}  # url -> the bytes `download` writes
        self.runs: list[tuple[list[str], dict]] = []
        self.downloads: list[str] = []
        self._answers: list = []  # (argv prefix, answer), the last set first
        self.vocabularies: dict[str, dict] = {}  # base -> what kbdd's MCP tool `vocabulary` answers for it
        self.server_version: str | None = "0.5.0"  # what kbdd's MCP server gives as its version in its handshake
        self.bases: Callable[[], list[dict]] = list  # what kbdd's MCP tool `bases` answers: the bases connected now
        self.mcp_opens: list[tuple[list[str], dict]] = []

    def on(self, prefix: list[str], answer: subprocess.CompletedProcess | Callable[[list, dict], subprocess.CompletedProcess]) -> None:
        """Answer every run whose argv starts with `prefix`, with a fixed result or a function of the argv and the environment additions
        (for an answer with an effect); the answer set last wins."""
        self._answers.insert(0, (list(prefix), answer))

    def run(self, args: list[str], env: dict | None = None, timeout: float = 120) -> subprocess.CompletedProcess:
        self.runs.append((list(args), dict(env or {})))
        for prefix, answer in self._answers:
            if list(args[: len(prefix)]) == prefix:
                return answer(list(args), dict(env or {})) if callable(answer) else answer
        raise FileNotFoundError(args[0])  # what subprocess raises for a program that is not there

    def which(self, name: str) -> str | None:
        return self.programs.get(name)

    def download(self, url: str, target: Path, timeout: float = 300) -> None:
        self.downloads.append(url)
        if url not in self.files:
            raise OSError(f"HTTP Error 404: Not Found ({url})")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(self.files[url])

    def open_mcp(self, command: list[str], env: dict | None = None, timeout: float = 30) -> FakeMcp:
        self.mcp_opens.append((list(command), dict(env or {})))
        return FakeMcp(self.vocabularies, self.server_version, self.bases)

    def platform(self) -> tuple[str, str]:
        return self.system


class FakeMcp:
    """kbdd's MCP server with two tools, `bases` and `vocabulary`; a base with no vocabulary is refused, as kbdd refuses a base that is
    not there."""

    def __init__(self, vocabularies: dict[str, dict], server_version: str | None = None, bases: Callable[[], list[dict]] = list) -> None:
        self.vocabularies = vocabularies
        self.server_version = server_version
        self.bases = bases

    def __enter__(self) -> FakeMcp:
        return self

    def __exit__(self, *exc: object) -> None:
        pass

    def call(self, tool: str, **arguments) -> dict:
        from kbdd_client import KbddToolError

        if tool == "bases":
            return {"bases": self.bases()}
        if tool != "vocabulary":
            raise AssertionError(f"setup asked kbdd's MCP for {tool}")
        if arguments.get("base") not in self.vocabularies:
            raise KbddToolError(f"no base {arguments.get('base')}")
        return self.vocabularies[arguments["base"]]
