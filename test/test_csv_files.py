# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from pocketwatch.core import csv_files
from pocketwatch.core.backup import ImportResult, merge_into
from pocketwatch.core.tracker import Tracker

T0 = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)
HOUR = timedelta(hours=1)

TOGGL = (
    "User,Email,Client,Project,Task,Description,Billable,"
    "Start date,Start time,End date,End time,Duration,Tags,Amount ()\n"
    'U,u@example.com,Acme,Website,,"Fix, test",No,{0},09:00:00,{0},10:30:00,01:30:00,,\n'
    "U,u@example.com,,,,Mail,No,{0},11:00:00,{0},11:15:00,00:15:00,,\n"
)
CLOCKIFY = (
    '"Project","Client","Description","Task","User","Email","Tags","Billable",'
    '"Start Date","Start Time","End Date","End Time","Duration (h)","Duration (decimal)"\n'
    '"Website","Acme","Fix","","U","u@example.com","","No",'
    '"12/21/2026","09:00:00 AM","12/21/2026","12:30:00 PM","03:30:00","3.50"\n'
)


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


def test_dates_from_spreadsheets():
    text = "Start;End;Note;Project\r\n21.12.2026 09:00;21.12.2026 10:00;x;Web\r\n;;;\r\n"
    backup = csv_files.read(text)
    assert backup.needs_zone and backup.month_first is None
    assert times(load(text)) == [(T0, T0 + HOUR)]


def test_toggl_in_time_zone():
    text = TOGGL.format("2026-12-21")
    backup = csv_files.read(text)
    assert backup.needs_zone and backup.month_first is None
    tracker = load(text, zone=ZoneInfo("Europe/Berlin"), unnamed="None")
    assert [p.name for p in tracker.projects] == ["Website", "None"]
    assert times(tracker)[0] == (T0 - HOUR, T0 + HOUR / 2)


def test_clockify_twelve_hours_month_first():
    backup = csv_files.read(CLOCKIFY)
    # 21 can't be a month
    assert backup.month_first is None
    assert times(load(CLOCKIFY)) == [(T0, T0 + 3.5 * HOUR)]


def test_ambiguous_dates():
    text = TOGGL.format("02/03/2026")
    assert csv_files.read(text).month_first is not None
    assert load(text).entries[0].start == datetime(2026, 3, 2, 9, tzinfo=UTC)
    assert load(text, month_first=True).entries[0].start == datetime(2026, 2, 3, 9, tzinfo=UTC)
    # the same either way
    assert csv_files.read(TOGGL.format("03/03/2026")).month_first is None


@pytest.mark.parametrize(
    "text",
    [
        "",
        "project,hours\nWeb,3\n",
        "project,start,end\nWeb,soon,later\n",
        "project,start,end\nWeb,2026-12-21\n",
        "project,start,end\nWeb,31/31/2026 09:00,31/31/2026 10:00\n",
        # one format per file
        "project,start,end\nWeb,21/12/2026 09:00,12/21/2026 10:00\n",
        "project,start,end\nWeb,21/12/2026 09:00 AM,21/12/2026 10:00\n",
    ],
)
def test_malformed(text):
    with pytest.raises(ValueError):
        csv_files.read(text)
