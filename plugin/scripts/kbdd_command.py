"""Where kbdd is on this machine: Sodan's own, in ~/.sodan/runtime/kbdd where setup installs it, or else the one on PATH.

The MCP launcher (kbdd_mcp.py), the plugin's kbdd client and setup all find kbdd here, so they never disagree on which kbdd runs.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import os
import shutil
from pathlib import Path
from typing import Callable


def sodan_bin(home: Path) -> Path:
    """The bin folder of Sodan's own Node, which setup unpacks when the system has no Node fit for kbdd."""
    return home / ".sodan" / "runtime" / "node" / "bin"


def sodan_prefix(home: Path) -> Path:
    """Sodan's own npm prefix: setup installs kbdd here (`npm i -g --prefix`) whichever Node runs npm, so it writes nothing outside ~/.sodan."""
    return home / ".sodan" / "runtime" / "kbdd"


def find(home: Path, which: Callable[[str], str | None] = shutil.which) -> tuple[list[str], dict[str, str]] | None:
    """The argv that runs kbdd and what it needs added to the environment; None when there is no kbdd.

    Sodan's own kbdd comes first: setup installs it only when the kbdd on PATH is absent or older than the pin, and that older one
    would otherwise shadow the update. The argv is a path, not the name, so a PATH changed below cannot pick another kbdd.
    """
    own = sodan_prefix(home) / "bin" / "kbdd"
    kbdd = str(own) if os.access(own, os.X_OK) else which("kbdd")
    if kbdd is None:
        return None
    node = sodan_bin(home)
    if not (node / "node").exists():
        return [kbdd], {}  # setup used the system's Node, fit for kbdd, which PATH already finds
    # kbdd's launcher starts with `#!/usr/bin/env node`: Sodan's node goes first, not a system node that may be too old for kbdd.
    return [kbdd], {"PATH": f"{node}{os.pathsep}{os.environ.get('PATH', '')}"}
