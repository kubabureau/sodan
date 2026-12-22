#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# ///
"""SubagentStop hook: when a panel role stops without having written "done", adds "stopped (hook)" to the sitting's stream.

It writes no message text: a role that reports through SubagentHandback leaves no report in last_assistant_message.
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
    session_id, agent_id = data.get("session_id"), data.get("agent_id")
    if not session_id or not agent_id or state.data_dir() is None:
        return
    found = state.stream_for(session_id)
    if found is None:
        return
    path, roles = found
    role = roles.get(agent_id)
    if role is None or state.last_event(path, role) == "done":
        return
    state.append_stream_line(path, role, "stopped (hook)")


if __name__ == "__main__":
    with contextlib.suppress(Exception):  # a hook must never break a session
        main()
    sys.exit(0)
