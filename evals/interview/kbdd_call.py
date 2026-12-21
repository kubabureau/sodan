#!/usr/bin/env python3
"""One kbdd MCP call from the shell, for an interview run against a test registry.

KBDD_HOME=<test registry> kbdd_call.py <tool> '<json arguments>'   prints kbdd's answer as JSON

The interviewer of a run uses this in place of the session's kbdd tools, which speak to the machine's real registry:
a test base connected there would leak into every session on the machine.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugin" / "scripts"))

from kbdd_client import KbddClient, KbddToolError  # noqa: E402


def main(argv: list[str]) -> int:
    if not os.environ.get("KBDD_HOME"):
        print("set KBDD_HOME to the run's test registry: this tool never speaks to the real one", file=sys.stderr)
        return 2
    tool, arguments = argv[0], json.loads(argv[1]) if len(argv) > 1 else {}
    try:
        with KbddClient(timeout=60.0) as kbdd:
            print(json.dumps(kbdd.call(tool, **arguments), ensure_ascii=False, indent=1))
    except KbddToolError as e:
        print(f"refused: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
