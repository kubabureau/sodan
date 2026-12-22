#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# ///
"""SessionEnd hook: records that the session ended, so the next session of its folder can offer its wrap-up.

Claude Code gives all SessionEnd hooks 1.5 seconds and discards their output, so this only writes one small file.
"""

import sys

try:  # a hook must never break a session, so no import may fail it: a module of the plugin may be missing or unreadable to this python3
    import contextlib
    import json

    import sodan_state as state
except Exception:
    sys.exit(0)


def main() -> None:
    data = json.load(sys.stdin)
    session_id = data.get("session_id")
    if not session_id or state.data_dir() is None:
        return
    fields = {"ended_at": state.now(), "transcript_path": data.get("transcript_path")}
    if not state.read_meta(session_id).get("cwd") and data.get("cwd"):
        fields["cwd"] = data["cwd"]
    state.write_meta(session_id, **fields)


if __name__ == "__main__":
    with contextlib.suppress(Exception):  # a hook must never break a session
        main()
    sys.exit(0)
