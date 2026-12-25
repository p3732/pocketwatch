# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

from datetime import UTC, datetime, timedelta

import pytest
from pocketwatch.core import csv_files
from pocketwatch.core.backup import ImportResult, merge_into
from pocketwatch.core.tracker import Tracker

T0 = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)
HOUR = timedelta(hours=1)


def load(text: str, **options) -> Tracker:
    tracker = Tracker()
    merge_into(tracker, csv_files.read(text), **options)
    return tracker


def times(tracker: Tracker) -> list[tuple[datetime, datetime]]:
    return [(e.start, e.end) for e in tracker.entries]


def test_round_trip():
    tracker = Tracker()
    web = tracker.add_project('Web, "site"', "blue")
    # fractions of seconds are dropped
    tracker.add_entry(web.id, T0 + timedelta(microseconds=700_000), T0 + HOUR)
    text = csv_files.export(tracker)
    assert text.splitlines()[0] == "project,start,end"
    backup = csv_files.read(text)
    assert not backup.needs_zone and backup.month_first is None
    assert merge_into(tracker, backup) == ImportResult(0, 0)
    copy = Tracker()
    assert merge_into(copy, backup) == ImportResult(1, 1)
    assert copy.projects[0].name == 'Web, "site"'
    assert times(copy) == [(T0, T0 + HOUR)]


def test_columns_by_name():
    text = (
        "Start;End;Note;Project\r\n"
        "2026-12-21 09:00;2026-12-21 10:00;x;Web\r\n"
        "2026-12-21 11:00;;running;Web\r\n"
        ";;;\r\n"
    )
    assert csv_files.read(text).needs_zone
    assert times(load(text)) == [(T0, T0 + HOUR)]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "project,hours\nWeb,3\n",
        "project,start,end\nWeb,soon,later\n",
        "project,start,end\nWeb,2026-12-21\n",
    ],
)
def test_malformed(text):
    with pytest.raises(ValueError):
        csv_files.read(text)
