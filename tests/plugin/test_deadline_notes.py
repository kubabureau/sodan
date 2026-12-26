"""Reads a deadline out of the text of its note, and says when it is time to tell it."""

from datetime import date

import pytest
from deadline_notes import BadDeadline, Deadline, Loudness, ParsedDeadline, find_loudness, is_closed, parse_deadline

DUE = date(2027, 3, 4)


def deadline(**changes) -> Deadline:
    fields = {"due": DUE, "warn_days": 30, "quiet_until": None, "base": "garden", "title": "The domain ends", "path": "deadlines/domain.md"}
    return Deadline(**{**fields, **changes})


def parse(front_matter: str) -> ParsedDeadline:
    text = f"---\ntype: deadline\n{front_matter}---\n\n# The domain ends\n\ndue: 1999-01-01\n"
    return parse_deadline(text=text, base="garden", title="The domain ends", path="deadlines/domain.md")


def test_a_note_with_a_day_alone_warns_thirty_days_before():
    assert parse("due: 2027-03-04\n") == ParsedDeadline(deadline(), faults=())


@pytest.mark.parametrize(
    ("front_matter", "changes"),
    [
        ("due: 2027-03-04\nwarn_days: 60\n", {"warn_days": 60}),
        ("due: 2027-03-04\nquiet_until: 2027-02-20\n", {"quiet_until": date(2027, 2, 20)}),
        ("due: '2027-03-04'  # the registry says so\n", {}),
        ('due: "2027-03-04"\nwarn_days: 0\n', {"warn_days": 0}),
        ("due: 2027-03-04\nwarn_days:\nquiet_until:\n", {}),
        ("due: 2027-03-04\nwarn_days: ~\nquiet_until: null\n", {}),
        # A key that is misspelt in a way anybody understands is understood: passed over, it would warn too late.
        ('due : 2027-03-04\n"warn_days": 90\n', {"warn_days": 90}),
        ("Due: 2027-03-04\nwarn-days: 90\n", {"warn_days": 90}),
        ("due: 2027-03-04\nwarnDays: 90\n", {"warn_days": 90}),
    ],
)
def test_the_fields_of_a_note_are_read_as_a_person_writes_them(front_matter, changes):
    assert parse(front_matter) == ParsedDeadline(deadline(**changes), faults=())


@pytest.mark.parametrize(
    ("front_matter", "field"),
    [
        ("status: open\n", "due"),
        ("due: in spring\n", "due"),
        ("due: 2027-02-30\n", "due"),
        ("due: 0001-01-01\n", "due"),
    ],
)
def test_a_note_without_a_readable_day_is_refused(front_matter, field):
    with pytest.raises(BadDeadline, match=f"`{field}`"):
        parse(front_matter)


@pytest.mark.parametrize(
    ("line", "field"),
    [
        ("warn_days: a month", "warn_days"),
        ("warn_days: -3", "warn_days"),
        ("quiet_until: later", "quiet_until"),
        ("warn: 90", "warn"),
        ("warn_day: 90", "warn_days"),
    ],
)
def test_a_bad_optional_field_is_named_and_does_not_hide_the_day(line, field):
    found = parse(f"due: 2027-03-04\n{line}\n")

    assert found.deadline == deadline()
    assert len(found.faults) == 1 and f"`{field}`" in found.faults[0]


@pytest.mark.parametrize("text", ["\ufeff---\ndue: 2027-03-04\n---\n", "---\r\ndue: 2027-03-04\r\nwarn_days: 30\r\n---\r\n"])
def test_a_note_from_windows_is_read(text):
    assert parse_deadline(text=text, base="garden", title="The domain ends", path="deadlines/domain.md").deadline == deadline()


@pytest.mark.parametrize(
    ("status", "closed"),
    [("done", True), ("Done", True), ("superseded", True), ("resolved", True), ("open", False), (None, False), ("waiting", False)],
)
def test_only_a_status_that_says_so_closes_a_deadline(status, closed):
    assert is_closed(status) is closed


@pytest.mark.parametrize(
    ("today", "changes", "loudness"),
    [
        (date(2027, 2, 1), {}, Loudness.SILENT),
        (date(2027, 2, 2), {}, Loudness.LINE),
        (date(2027, 2, 24), {}, Loudness.LINE),
        (date(2027, 2, 25), {}, Loudness.FIRST),
        (DUE, {}, Loudness.FIRST),
        (date(2027, 6, 1), {}, Loudness.FIRST),
        # A short warning time is the user's word: the last seven days do not make it longer.
        (date(2027, 3, 1), {"warn_days": 2}, Loudness.SILENT),
        (date(2027, 3, 2), {"warn_days": 2}, Loudness.FIRST),
        # "Remind me in a week" holds however near the day is, and ends by itself.
        (date(2027, 3, 3), {"quiet_until": date(2027, 3, 5)}, Loudness.SILENT),
        (date(2027, 3, 5), {"quiet_until": date(2027, 3, 5)}, Loudness.FIRST),
    ],
)
def test_a_deadline_grows_louder_as_its_day_comes(today, changes, loudness):
    assert find_loudness(deadline=deadline(**changes), today=today) is loudness
