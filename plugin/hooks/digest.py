"""Puts what goes on in all bases into the few lines a session starts with: the deadlines that come near, the decisions of the
folder's own project, and one line for each other project. It knows neither kbdd nor the clock.

The lines say where something new is, not what it says: the session reads a base when the talk comes to it.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

from datetime import date, timedelta

from base_reader import Overview, Project
from deadline_notes import Loudness, find_loudness
from decision_notes import Decision, newest_first

DAYS = 7
# The digest is in the context of every session, so each list has an end. The journal has none.
MAX_HOME_TITLES = 5
MAX_PROJECTS = 20
MAX_DEADLINES = 10


def render_deadlines(*, overview: Overview, today: date, told_today: set[str]) -> list[str]:
    """The deadlines whose time has come. One that is near is said first in the answer, unless a session said it today."""
    lines = [f"sodan: not read, so a deadline may be missing: {fault}" for fault in overview.faults]
    due = sorted((d for d in overview.deadlines if find_loudness(deadline=d, today=today) is not Loudness.SILENT), key=lambda d: (d.due, d.title))

    if not due:
        return lines

    first = find_first(overview=overview, today=today) - told_today
    lines.append("sodan: deadlines:")

    for deadline in due[:MAX_DEADLINES]:
        mark = "!" if deadline.key in first else " "
        lines.append(f"{mark} {deadline.due}  {_describe_distance((deadline.due - today).days)}  {deadline.title}  ({deadline.key})")

    if len(due) > MAX_DEADLINES:
        lines.append(f"  {len(due) - MAX_DEADLINES} more deadlines, all of them later.")

    if first:
        lines.append("sodan: begin your next answer with the deadlines marked !, before anything else, and offer to deal with them.")

    return lines


def find_first(*, overview: Overview, today: date) -> set[str]:
    """The keys of the deadlines that are near or past."""
    return {d.key for d in overview.deadlines if find_loudness(deadline=d, today=today) is Loudness.FIRST}


def render_decisions(*, overview: Overview, home: str | None, today: date) -> list[str]:
    first_day = (today - timedelta(days=DAYS - 1)).isoformat()
    recent = [d for d in newest_first(overview.decisions, first_base=home) if d.date >= first_day]

    if not recent:
        return [f"sodan: no decisions in the last {DAYS} days in any base."]

    # The decisions come newest first, so the projects do too.
    by_project: dict[Project, list[Decision]] = {}

    for decision in recent:
        by_project.setdefault(overview.projects[decision.base], []).append(decision)

    lines = [f"sodan: decisions of the last {DAYS} days in all bases:"]

    if home:
        own = overview.projects[home]
        lines += _render_home(project=own, decisions=by_project.pop(own, []))

    others = list(by_project.items())
    lines += [_render_project(project=project, decisions=decisions) for project, decisions in others[:MAX_PROJECTS]]

    if len(others) > MAX_PROJECTS:
        lines.append(f"  {len(others) - MAX_PROJECTS} more projects; /sodan:journal lists them.")

    lines.append("sodan: this is an overview. Read a project's base before you advise on it.")

    return lines


def _render_home(*, project: Project, decisions: list[Decision]) -> list[str]:
    name = f"  here, {_describe_project(project)}"

    if not decisions:
        return [f"{name}  none"]

    shown = decisions[:MAX_HOME_TITLES]
    count = f"{len(decisions)}:" if len(shown) == len(decisions) else f"{len(decisions)}, the latest {len(shown)}:"

    return [f"{name}  {count}", *(f"    {d.date}  {d.title}  ({d.base}: {d.path})" for d in shown)]


def _render_project(*, project: Project, decisions: list[Decision]) -> str:
    latest = decisions[0]

    return f"  {_describe_project(project)}  {len(decisions)}, the latest: {latest.title}  ({latest.date}, {latest.base})"


def _describe_project(project: Project) -> str:
    return f"{project.name} ({project.category})" if project.category else project.name


def _describe_distance(days_left: int) -> str:
    if days_left == 0:
        return "today"

    count = abs(days_left)
    days = "1 day" if count == 1 else f"{count} days"

    return f"in {days}" if days_left > 0 else f"{days} ago"
