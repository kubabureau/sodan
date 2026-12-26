#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# ///
"""SessionStart hook: tells the session its sodan id and rules, and offers the wrap-up of earlier sessions of this folder.

Claude Code adds what this prints to the session's context. It never fails a session: on any error it prints nothing.
"""

import sys

try:  # a hook must never break a session, so no import may fail it: a module of the plugin may be missing or unreadable to this python3
    import contextlib
    import json
    import os
    from datetime import date
    from pathlib import Path

    import sodan_state as state
    from move_sessions import move_sessions

    # The kbdd client and the rules of what a decision and a deadline are live in scripts/, shared with the skills' scripts.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

    from base_reader import read_overview, to_line
    from digest import find_first, find_morning_key, render_deadlines, render_decisions, render_morning, render_questions
    from kbdd_client import KbddClient, KbddUnavailable
    from question_store import DamagedStore, find_open, read_store
except Exception:
    sys.exit(0)


def main() -> None:
    data = json.load(sys.stdin)
    session_id, cwd = data.get("session_id"), data.get("cwd")
    if not session_id or not cwd:
        return
    not_moved = move_from_plugin_data()
    meta = state.read_meta(session_id)
    # A resumed session is live again: clear its end, so no other session offers its wrap-up.
    state.write_meta(
        session_id, cwd=cwd, transcript_path=data.get("transcript_path"), started_at=meta.get("started_at") or state.now(), ended_at=None
    )
    state.forget_sessions_without_log(exclude=session_id)

    plugin = Path(os.environ.get("CLAUDE_PLUGIN_ROOT", Path(__file__).resolve().parents[1]))
    print(f"sodan session: {session_id}")
    print(f"sodan plugin: {plugin}")
    print(f"sodan data: {state.data_dir()}")
    print(f"sodan rules: {plugin / 'base' / 'rules' / 'session.md'} (read them now; they hold for this whole session)")
    if not_moved:
        print(not_moved)

    same, others = state.pending_sessions(cwd, exclude=session_id)
    for s in same:
        when = s.started_at[:16].replace("T", " ")
        decisions = "decision" if s.unwritten == 1 else "decisions"
        print(f"sodan: the session {s.session_id} of {when} here ended with {s.unwritten} {decisions} not yet written. Offer its wrap-up.")
    if others:
        print(f"sodan: {others} more in other folders.")

    print_digest(Path(cwd))
    print_morning()


def move_from_plugin_data() -> str:
    """Bring the session files of 0.3.0 and earlier to sodan's folder; the line to print when that fails, else nothing."""
    plugin_data = os.environ.get("CLAUDE_PLUGIN_DATA")
    if not plugin_data:
        return ""
    try:
        move_sessions(Path(plugin_data))
    except Exception as e:
        return (
            f"sodan: the session files in {Path(plugin_data) / 'sessions'} could not be moved to {state.data_dir()} ({e}). "
            "Tell the user: decisions of earlier sessions may wait there. The next session start tries again."
        )
    return ""


def print_digest(cwd: Path) -> None:
    """What goes on in all bases, so advice starts from what was decided; when that fails, one line that the memory is missing."""
    today = date.today()

    try:
        with KbddClient() as kbdd:
            overview = read_overview(kbdd=kbdd, folder=cwd)

        told_today = state.read_told(day=today.isoformat())
        lines = render_deadlines(overview=overview, today=today, told_today=told_today)
        lines += render_decisions(overview=overview, home=overview.home, today=today)
        print("\n".join(lines))
    except Exception as error:  # not only a kbdd that is away: a digest that is missing without a word reads as "nothing to tell"
        what = "kbdd is not reachable" if isinstance(error, KbddUnavailable) else "the bases could not be read"
        print(f"sodan: {what} ({to_line(error)}), so no decision and no deadline is known: say so before you advise from memory.")
        return

    # After the print: a deadline counts as told only when the session has it.
    state.remember_told(keys=find_first(overview=overview, today=today), day=today.isoformat())


def print_morning() -> None:
    """What the user's morning task left: whether it still runs, and its questions."""
    today = date.today()
    told_today = state.read_told(day=today.isoformat())
    report = state.read_morning()
    lines = render_morning(report=report, today=today, told_today=told_today)
    keys = {find_morning_key(report)} if lines else set()

    try:
        waiting = find_open(questions=read_store(state.data_dir()).questions, today=today)
        lines += render_questions(questions=waiting, told_today=told_today)
        keys |= {question.key for question in waiting}
    except DamagedStore as error:
        lines.append(f"sodan: the questions of Claude are not known: {to_line(error)}")

    if lines:
        print("\n".join(lines))

    state.remember_told(keys=keys, day=today.isoformat())


if __name__ == "__main__":
    with contextlib.suppress(Exception):  # a hook must never break a session
        main()
    sys.exit(0)
