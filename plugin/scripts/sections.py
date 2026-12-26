#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# ///
"""The headings a base gives the sections a note of one type must carry, by id, so a skill writes them in the base's language.

sections.py --base NAME --type TYPE     prints one JSON object, section id -> heading, for example
                                        {"decision": "Решение", "reason": "Причина", ..., "closed-by": "Чем закрыто"}

The ids come from kbdd's `vocabulary`: each item of `required` may carry an `id`. An older kbdd, or a base that declares no ids
(as many English bases), is read by the English heading instead, and an id the type needs but the base never declares takes
its English default. So a skill hard-codes ids, never headings.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import argparse
import json
import sys

from kbdd_client import KbddClient, KbddToolError, KbddUnavailable

DEFAULT_HEADINGS = {
    "decision": "Decision",
    "reason": "Reason",
    "options-rejected": "Options rejected",
    "source": "Source",
    "closed-by": "Closed by",
    "words": "In my words",
    "what-happens": "What happens",
    "what-to-do": "What to do",
    "how-to-check": "How to check",
}

# The sections sodan writes into a note of each type. `closed-by` is asked of any superseded note, so every type needs it.
_WRITTEN = {
    "decision": ("decision", "reason", "options-rejected", "source"),
    "about": ("words",),
    "deadline": ("what-happens", "what-to-do", "how-to-check"),
}
_FOR_EVERY_TYPE = ("closed-by",)

_BY_ENGLISH_HEADING = {heading: id_ for id_, heading in DEFAULT_HEADINGS.items()}
KBDD_TIMEOUT = 10.0  # one handshake and one call


def headings(vocabulary: dict, note_type: str) -> dict[str, str]:
    """Section id -> heading for a note of `note_type`: the base's demands first, in their order, then the defaults it leaves out."""
    found: dict[str, str] = {}
    for item in vocabulary.get("required") or []:
        when = item.get("when") or {}
        # kbdd's rule: a demand speaks of a note when its type is the note's or is not given; a status-only demand speaks of every type.
        # `when.type` is one type or null, never a list: kbdd's base.yaml parser makes it a string and its `vocabulary` schema says so.
        if when.get("type") not in (None, note_type):
            continue
        section = item.get("section")
        if section is None:
            continue  # a label demand asks for a list item `- <label>:`, not a heading
        id_ = item.get("id") or _BY_ENGLISH_HEADING.get(section)
        if id_ is None:
            continue  # no id and no English heading to know it by: guessing would put text under the wrong heading
        found.setdefault(id_, section)
    for id_ in _WRITTEN.get(note_type, ()) + _FOR_EVERY_TYPE:
        found.setdefault(id_, DEFAULT_HEADINGS[id_])
    return found


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="sections.py")
    parser.add_argument("--base", required=True)
    parser.add_argument("--type", required=True, dest="note_type")
    args = parser.parse_args(argv)
    try:
        with KbddClient(timeout=KBDD_TIMEOUT) as kbdd:
            vocabulary = kbdd.call("vocabulary", base=args.base)
    except KbddUnavailable as e:
        print(f"kbdd is not reachable ({e}): the memory is missing.")
        return 1
    except KbddToolError as e:
        print(f"kbdd refused base {args.base}: {e}", file=sys.stderr)
        return 2
    # The headings go into notes as they stand, so the base's letters stay letters, not \u escapes.
    print(json.dumps(headings(vocabulary, args.note_type), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
