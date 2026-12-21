"""The order of a decision list: dates newest first; within a day the session folder's base first, then titles A to Z.

kbdd gives only the date of a decision, so nothing orders a day by time. A reverse sort on (date, base, title) would also reverse
the titles, and in ASCII order, so a title could drop out of the session start's 10 lines.
"""

from decision_notes import Decision, newest_first


def d(date, base, title):
    return Decision(date, base, title, f"{base}/{title}.md")


def titles(decisions):
    return [x.title for x in decisions]


def test_a_day_is_ordered_by_title_a_to_z_ignoring_case():
    # The old reverse sort gave alpha, Charlie, Bravo: lower case before upper, and each case Z to A.
    day = [d("2026-12-10", "b", "Bravo"), d("2026-12-10", "b", "alpha"), d("2026-12-10", "b", "Charlie")]
    assert titles(newest_first(day)) == ["alpha", "Bravo", "Charlie"]


def test_dates_stay_newest_first_whatever_the_titles():
    mixed = [d("2026-12-09", "b", "A old"), d("2026-12-11", "b", "Z new"), d("2026-12-10", "b", "M mid")]
    assert titles(newest_first(mixed)) == ["Z new", "M mid", "A old"]


def test_the_folders_base_comes_first_within_a_day_and_only_within_it():
    mixed = [
        d("2026-12-10", "other", "A other"),
        d("2026-12-10", "home", "Z home"),
        d("2026-12-10", "other", "B other"),
        d("2026-12-11", "other", "Newer other"),
    ]
    assert titles(newest_first(mixed, first_base="home")) == ["Newer other", "Z home", "A other", "B other"]


def test_without_a_folder_the_bases_mix_by_title():
    mixed = [d("2026-12-10", "z-base", "A first"), d("2026-12-10", "a-base", "B second")]
    assert titles(newest_first(mixed)) == ["A first", "B second"]


def test_undated_decisions_are_left_out():
    assert newest_first([d(None, "b", "undated"), d("2026-12-10", "b", "dated")]) == [d("2026-12-10", "b", "dated")]
