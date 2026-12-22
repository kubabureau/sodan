#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# ///
"""SessionStart hook: tells the session its Sodan id and rules, and offers the wrap-up of earlier sessions of this folder.

Claude Code adds what this prints to the session's context. It never fails a session: on any error it prints nothing.
"""

import sys

try:  # a hook must never break a session, so no import may fail it: a module of the plugin may be missing or unreadable to this python3
    import contextlib
    import json
    import os
    from pathlib import Path

    import sodan_state as state

    # The kbdd client and the rule of what a decision is live in scripts/, shared with the journal script.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

    from kbdd_client import KbddClient, KbddUnavailable
    from recent_decisions import recent, render
except Exception:
    sys.exit(0)


def main() -> None:
    data = json.load(sys.stdin)
    session_id, cwd = data.get("session_id"), data.get("cwd")
    if not session_id or not cwd or state.data_dir() is None:
        return
    meta = state.read_meta(session_id)
    # A resumed session is live again: clear its end, so no other session offers its wrap-up.
    state.write_meta(
        session_id, cwd=cwd, transcript_path=data.get("transcript_path"), started_at=meta.get("started_at") or state.now(), ended_at=None
    )
    state.forget_sessions_without_log(exclude=session_id)

    plugin = Path(os.environ.get("CLAUDE_PLUGIN_ROOT", Path(__file__).resolve().parents[1]))
    print(f"Sodan session: {session_id}")
    print(f"Sodan plugin: {plugin}")
    print(f"Sodan data: {state.data_dir()}")
    print(f"Sodan rules: {plugin / 'base' / 'rules' / 'session.md'} (read them now; they hold for this whole session)")

    same, others = state.pending_sessions(cwd, exclude=session_id)
    for s in same:
        when = s.started_at[:16].replace("T", " ")
        decisions = "decision" if s.unwritten == 1 else "decisions"
        print(f"Sodan: the session {s.session_id} of {when} here ended with {s.unwritten} {decisions} not yet written. Offer its wrap-up.")
    if others:
        print(f"Sodan: {others} more in other folders.")

    print_recent_decisions(Path(cwd))


def print_recent_decisions(cwd: Path) -> None:
    """The folder's recent decisions, so advice starts from what was decided; without kbdd, one line that the memory is missing."""
    try:
        with KbddClient() as kbdd:
            bases, decisions = recent(kbdd, cwd)
    except KbddUnavailable as e:
        print(f"Sodan: kbdd is not reachable ({e}), so the bases are out of reach: say so before you advise from memory.")
        return
    for line in render(bases, decisions):
        print(line)


if __name__ == "__main__":
    with contextlib.suppress(Exception):  # a hook must never break a session
        main()
    sys.exit(0)
