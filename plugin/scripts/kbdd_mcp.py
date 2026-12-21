#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# ///
"""The plugin's MCP server for kbdd: finds kbdd (kbdd_command.py) and replaces itself with `kbdd mcp`.

The plugin's .mcp.json runs this script, not `kbdd` itself, because setup may have installed kbdd in ~/.sodan/runtime/kbdd, outside
the user's PATH, and kbdd may need Sodan's own Node first on PATH. Without kbdd it says on stderr, which Claude Code shows with the
server's failure, that Sodan's setup installs it.
"""

import os
import sys
from pathlib import Path

from kbdd_command import find


def main() -> int:
    found = find(Path.home())
    if found is None:
        print("kbdd is not installed: run Sodan's setup skill (/sodan:setup), which installs it, then restart Claude Code.", file=sys.stderr)
        return 1
    argv, additions = found
    os.execvpe(argv[0], [*argv, "mcp"], {**os.environ, **additions})  # the server's stdin and stdout pass to kbdd unchanged


if __name__ == "__main__":
    sys.exit(main())
