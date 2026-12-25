# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

from datetime import UTC, datetime, timedelta

import pytest
from pocketwatch.core import stt
from pocketwatch.core.backup import ImportResult, merge_into
from pocketwatch.core.tracker import Tracker

T0 = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)
MS0 = int(T0.timestamp() * 1000)

BACKUP = (
    "app simple time tracker\n"
    "recordType\t1\tDay Job\tic_category_24px\t9\t0\t\t\t\t\t\t0\t\n"
    "recordType\t2\tChores\tic_category_24px\t42\t0\t\t\t\t\t\t0\t\n"
    f"record\t1\t1\t{MS0}\t{MS0 + 3_600_000}\t\t\n"
    f"record\t2\t2\t{MS0 + 3_600_000}\t{MS0 + 5_400_000}\tsome comment\t\n"
    f"record\t3\t7\t{MS0}\t{MS0 + 1000}\t\t\n"
    f"record\t4\t1\t{MS0}\t{MS0}\t\t\n"
    "recordTag\t1\t1\ttag\t0\t\t\t\n"
    "prefs\tstatisticsRange\t1\n"
)


def import_into(tracker: Tracker, text: str) -> ImportResult:
    return merge_into(tracker, stt.read(text))


def test_import_adds_projects_and_entries():
    tracker = Tracker()
    result = import_into(tracker, BACKUP)
    assert result == ImportResult(projects=2, entries=2)
    day_job, chores = tracker.projects
    assert (day_job.name, day_job.color) == ("Day Job", "teal")
    # unknown color ids get a free color
    assert chores.color != "teal"
    first, second = tracker.entries
    assert (first.project_id, first.start, first.end) == (
        day_job.id,
        T0,
        T0 + timedelta(hours=1),
    )
    assert second.project_id == chores.id
    assert second.end - second.start == timedelta(minutes=30)
    # aware local times
    assert first.start.tzinfo is not None


def test_import_reuses_projects_and_skips_known_entries():
    tracker = Tracker()
    existing = tracker.add_project("Day Job", "blue")
    import_into(tracker, BACKUP)
    result = import_into(tracker, BACKUP)
    assert result == ImportResult(projects=0, entries=0)
    assert [p.name for p in tracker.projects] == ["Day Job", "Chores"]
    assert existing.color == "blue"
    assert len(tracker.entries) == 2


@pytest.mark.parametrize(
    "text",
    [
        "",
        "{}",
        "app simple time tracker\nrecord\t1\t1\tsoon\tlater\t\t\n",
    ],
)
def test_import_rejects_other_files_unchanged(text):
    tracker = Tracker()
    tracker.add_project("Website", "blue")
    with pytest.raises(ValueError):
        import_into(tracker, text)
    assert len(tracker.projects) == 1 and not tracker.entries


def test_export_round_trip():
    tracker = Tracker()
    web = tracker.add_project("Web\tsite", "orange")
    mail = tracker.add_project("Emails", "slate")
    tracker.add_entry(web.id, T0, T0 + timedelta(minutes=90))
    tracker.add_entry(mail.id, T0 + timedelta(hours=2), T0 + timedelta(hours=3))
    # running sessions are not exported
    tracker.start(mail.id, T0 + timedelta(hours=4))
    text = stt.export(tracker)

    lines = text.splitlines()
    assert lines[0] == "app simple time tracker"
    assert lines[1].split("\t") == [
        "recordType", "1", "Web site", "ic_category_24px", "15", "0",
        "", "", "", "", "", "", "0", "",
    ]  # fmt: skip
    assert lines[3].split("\t") == ["record", "1", "1", str(MS0), str(MS0 + 5_400_000), "", ""]
    assert len(lines) == 5

    copy = Tracker()
    assert import_into(copy, text) == ImportResult(projects=2, entries=2)
    assert [(p.name, p.color) for p in copy.projects] == [
        ("Web site", "orange"),
        ("Emails", "slate"),
    ]
    assert [(e.start, e.end) for e in copy.entries] == [(e.start, e.end) for e in tracker.entries]
