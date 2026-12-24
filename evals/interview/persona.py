#!/usr/bin/env python3
"""The persona's next reply in an interview run: a separate headless Claude that knows only its card and the transcript so far.

persona.py --card CARD.md --transcript TRANSCRIPT.md [--model sonnet]   prints the reply on stdout

A separate process keeps the persona blind to the interviewer's skill: playing both sides in one context would leak the rules.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

# No hooks (a persona run must not open sodan sessions), and no reply language or output style from the user settings.
ISOLATED = '{"disableAllHooks": true, "language": "", "outputStyle": "default"}'

RULES = """You play one invented person in a conversation with an AI interviewer. Your card below says who you are and how you answer.
Stay in the role. Answer only as that person, in the card's language, in the person's usual length. Never mention that you are an AI or a persona.
Reply with the person's next message only: no stage directions, no quotation marks around it.
If the interviewer proposes a note and asks whether to write it, answer as the person would: usually yes, sometimes with a small correction.

Your card:
"""


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="persona.py")
    parser.add_argument("--card", required=True, type=Path)
    parser.add_argument("--transcript", required=True, type=Path)
    parser.add_argument("--model", default="sonnet")
    args = parser.parse_args(argv)
    system = RULES + args.card.read_text()
    prompt = "The conversation so far:\n\n" + args.transcript.read_text() + "\n\nYour next message:"
    out = subprocess.run(
        [
            "claude",
            "-p",
            "--no-session-persistence",
            "--settings",
            ISOLATED,
            "--model",
            args.model,
            "--tools",
            "",
            "--system-prompt",
            system,
            "--",
            prompt,
        ],
        capture_output=True,
        text=True,
        timeout=300,
        cwd=args.card.parent,
    )
    if out.returncode != 0:
        print(out.stderr, file=sys.stderr)
        return out.returncode
    print(out.stdout.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
