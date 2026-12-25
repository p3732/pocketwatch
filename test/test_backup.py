# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from pocketwatch.core.backup import Backup, ImportResult, Record, merge_into
from pocketwatch.core.tracker import Tracker

T0 = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)
HOUR = timedelta(hours=1)


def times(tracker: Tracker) -> list[tuple[datetime, datetime]]:
    return [(e.start, e.end) for e in tracker.entries]


def test_known_entries_are_compared_by_second():
    tracker = Tracker()
    web = tracker.add_project("Web", "blue")
    tracker.add_entry(web.id, T0 + timedelta(microseconds=700_000), T0 + HOUR)
    backup = Backup([Record("web", T0, T0 + HOUR), Record("web", T0 + HOUR, T0 + 2 * HOUR)])
    assert merge_into(tracker, backup) == ImportResult(projects=0, entries=1)


def test_end_of_daylight_saving_time():
    record = Record("A", datetime(2026, 10, 25, 2, 50), datetime(2026, 10, 25, 2, 10))
    tracker = Tracker()
    merge_into(tracker, Backup([record]), ZoneInfo("Europe/Berlin"))
    assert times(tracker) == [
        (datetime(2026, 10, 25, 0, 50, tzinfo=UTC), datetime(2026, 10, 25, 1, 10, tzinfo=UTC))
    ]


def test_same_project_name_in_different_groups():
    end = T0 + HOUR
    records = [
        Record("Website", T0, end, "Acme"),
        Record("Website", T0, end, "Other"),
        Record("Mail", T0, end, "Acme"),
    ]
    tracker = Tracker()
    merge_into(tracker, Backup(records))
    assert [p.name for p in tracker.projects] == ["Website (Acme)", "Website (Other)", "Mail"]
