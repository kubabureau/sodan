#!/usr/bin/env python3
"""Prepares one interview run: a fresh starter base in a test registry, and a Sodan session of its own, with its decision file.

prepare.py --run DIR --language CODE      makes DIR/base, DIR/kbdd-home, DIR/plugin-data; prints the values the interviewer uses

Nothing touches the machine's real kbdd registry or the plugin's real data: a run is a folder that can be thrown away.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import uuid
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
sys.path.insert(0, str(PLUGIN / "scripts"))
sys.path.insert(0, str(PLUGIN / "hooks"))

import sodan_state as state  # noqa: E402
from starter_base import TEMPLATE, make_starter  # noqa: E402


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="prepare.py")
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--language", required=True)
    args = parser.parse_args(argv)
    run = args.run.resolve()
    base, home, data = run / "base", run / "kbdd-home", run / "plugin-data"
    home.mkdir(parents=True)
    data.mkdir()
    make_starter(TEMPLATE, base, "me", args.language)
    env = {**os.environ, "KBDD_HOME": str(home)}

    def sh(*cmd: str) -> None:
        subprocess.run(cmd, cwd=base, env=env, check=True, capture_output=True, text=True)

    sh("git", "init", "-q")
    # The base's own author, so wrap-up's commit in the run records no one's real e-mail.
    sh("git", "config", "user.name", "Run")
    sh("git", "config", "user.email", "run@localhost")
    sh("kbdd", "build", str(base))
    sh("git", "add", "-A")
    sh("git", "commit", "-q", "-m", "the starter base")
    sh("kbdd", "connect", str(base), "--as", "me")
    session = str(uuid.uuid4())
    state.use_data_dir(str(data))
    state.write_meta(session, cwd=str(run), transcript_path=None, started_at=state.now(), ended_at=None)
    print(f"KBDD_HOME={home}")
    print(f"Sodan session: {session}")
    print(f"Sodan plugin: {PLUGIN}")
    print(f"Sodan data: {data}")
    print(f"base: me at {base}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
