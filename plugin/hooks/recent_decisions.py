"""The decisions of the last days that a session in a given folder should know before it advises, read from kbdd in code.

Which bases a folder sees: the innermost base around it, the neighbours that base declares, and the bases that declare it a neighbour.
The last part matters for a public base, which names no private neighbour while its decisions live in one. A base outside that set,
another project's for example, never reaches the session. What counts as a decision, and its date,
is `decision_notes.py`'s rule, shared with the journal.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

from datetime import date, timedelta
from pathlib import Path

from decision_notes import Decision, newest_first, read_decisions
from kbdd_client import KbddClient

DAYS = 7
MAX_LINES = 10


def _neighbours_of(base: dict) -> set[str]:
    """The names a base declares as neighbours, from kbdd's `bases` answer (kbdd 0.5.0): its `bases:` map, link word to name.

    The connections base answers paths here, not names; a path never matches a base's name, so it adds nothing to a scope.
    """
    return set((base.get("neighbours") or {}).values())


def _known_as(base: dict) -> set[str]:
    # kbdd lets a base name a neighbour by the name that neighbour declares or by the word it is connected under; accept either.
    return {base["name"], base.get("declares") or base["name"]}


def scope(bases: list[dict], cwd: Path) -> list[dict]:
    """The bases a session in `cwd` may see, the folder's own base first; empty when `cwd` is in no base."""
    folder = cwd.resolve()
    around = [b for b in bases if folder == Path(b["root"]).resolve() or Path(b["root"]).resolve() in folder.parents]
    if not around:
        return []
    home = max(around, key=lambda b: len(Path(b["root"]).resolve().parts))
    named_by_home = _neighbours_of(home)
    seen = [home]
    for base in bases:
        if base is home:
            continue
        # Both directions, one step only: a neighbour's neighbour is not this folder's business.
        if _known_as(base) & named_by_home or _known_as(home) & _neighbours_of(base):
            seen.append(base)
    return seen


def recent(kbdd: KbddClient, cwd: Path, today: date | None = None, days: int = DAYS) -> tuple[list[str], list[Decision]]:
    """The names of the bases `cwd` sees, and their decisions of the last `days` days, newest first."""
    first_day = ((today or date.today()) - timedelta(days=days - 1)).isoformat()
    bases = [b["name"] for b in scope(kbdd.call("bases")["bases"], cwd)]
    # The folder's own base leads each day: scope() puts it first, and it is what the session is about.
    found = [d for d in newest_first(read_decisions(kbdd, bases)[1], first_base=bases[0] if bases else None) if d.date >= first_day]
    return bases, found


def render(bases: list[str], decisions: list[Decision], limit: int = MAX_LINES) -> list[str]:
    """The lines the session start prints."""
    if not bases:
        return ["Sodan: this folder is in no kbdd base, so no recent decisions are shown."]
    where = ", ".join(bases)
    if not decisions:
        return [f"Sodan: no decisions in the last {DAYS} days in {where}."]
    lines = [f"Sodan: decisions of the last {DAYS} days in {where}. Read the ones on your subject before you advise on it:"]
    lines += [f"  {d.date}  {d.base}  {d.title}  ({d.path})" for d in decisions[:limit]]
    if len(decisions) > limit:
        lines.append(f"Sodan: {len(decisions) - limit} more; /sodan:journal lists them.")
    return lines
