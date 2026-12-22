"""Every side effect of Sodan's setup: processes, kbdd's MCP, downloads, the home folder and the platform, behind one object.

Setup's steps reach the machine only through `Machine`, so the tests run every step against a fake (tests/plugin/setup/fake_machine.py)
with a temporary home, and no test starts a real installer or opens the network. Files under `home` are the steps' own business.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import os
import platform
import shutil
import subprocess
import urllib.request
from pathlib import Path

from kbdd_client import KbddClient


class Machine:
    """The real machine: the user's home, `subprocess`, `shutil.which`, `urllib` and `platform`."""

    def __init__(self, home: Path | None = None) -> None:
        self.home = home or Path.home()

    def run(self, args: list[str], env: dict | None = None, timeout: float = 120) -> subprocess.CompletedProcess:
        """Run a program and capture its text; `env` holds additions to this process's environment, not a whole environment."""
        full = {**os.environ, **env} if env else None
        return subprocess.run(args, capture_output=True, text=True, env=full, timeout=timeout)

    def which(self, name: str) -> str | None:
        return shutil.which(name)

    def download(self, url: str, target: Path, timeout: float = 300) -> None:
        """Save the body of `url` at `target`; on any failure no partial file stays behind."""
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with urllib.request.urlopen(url, timeout=timeout) as answer, target.open("wb") as out:
                shutil.copyfileobj(answer, out)
        except BaseException:
            target.unlink(missing_ok=True)
            raise

    def open_mcp(self, command: list[str], env: dict | None = None, timeout: float = 30) -> KbddClient:
        """A client to kbdd's MCP server, for what kbdd answers only there (a base's vocabulary); use it in a `with`."""
        return KbddClient(command=tuple(command), timeout=timeout, env=env)

    def platform(self) -> tuple[str, str]:
        """The system and the processor, as Python names them: ("Darwin", "arm64"), ("Linux", "x86_64"), ("Linux", "aarch64")."""
        return platform.system(), platform.machine()
