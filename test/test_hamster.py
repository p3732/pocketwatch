# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

import sqlite3
from datetime import UTC, datetime, timedelta

import pytest
from pocketwatch.core import hamster
from pocketwatch.core.backup import Backup, merge_into
from pocketwatch.core.tracker import Tracker

T0 = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)
HOUR = timedelta(hours=1)


def load(backup: Backup) -> Tracker:
    tracker = Tracker()
    merge_into(tracker, backup)
    return tracker


def times(tracker: Tracker) -> list[tuple[datetime, datetime]]:
    return [(e.start, e.end) for e in tracker.entries]


def test_xml():
    text = (
        '<?xml version="1.0" ?><activities>'
        '<activity name="Coding" start_time="2026-12-21 09:00" end_time="2026-12-21 10:00"'
        ' duration_minutes="60" category="Work" description="" tags="a, b"/>'
        '<activity name="Coding" start_time="2026-12-21 11:00" end_time="None"'
        ' duration_minutes="5" category="Work" description="" tags=""/>'
        "</activities>"
    )
    assert hamster.read_xml(text.encode()).needs_zone
    tracker = load(hamster.read_xml(text.encode()))
    assert [p.name for p in tracker.projects] == ["Coding"]
    assert times(tracker) == [(T0, T0 + HOUR)]


def test_tsv_with_translated_header():
    text = (
        "Aktivität\tBeginn\tEnde\tMinuten\tKategorie\tBeschreibung\tTags\n"
        "Coding\t2026-12-21 09:00\t2026-12-21 10:00\t60\tWork\ta\u2028b\t\n"
        "Coding\t2026-12-21 11:00\t\t5\tWork\t\t\n"
    )
    assert hamster.read_tsv(text).needs_zone
    tracker = load(hamster.read_tsv(text))
    assert [p.name for p in tracker.projects] == ["Coding"]
    assert times(tracker) == [(T0, T0 + HOUR)]


def test_database():
    connection = sqlite3.connect(":memory:")
    connection.executescript("""
        CREATE TABLE categories(id integer primary key, name varchar2(500));
        CREATE TABLE activities(id integer primary key, name varchar2(500), category_id integer);
        CREATE TABLE facts(id integer primary key, activity_id integer,
                           start_time timestamp, end_time timestamp, description varchar2);
        INSERT INTO categories VALUES (1, 'Work');
        INSERT INTO activities VALUES (1, 'Coding', 1), (2, 'Rest', -1);
        INSERT INTO facts VALUES
            (1, 1, '2026-12-21 09:00:00', '2026-12-21 10:00:00', NULL),
            (2, 2, '2026-12-21 10:00:00', '2026-12-21 11:00:00', NULL),
            (3, 1, '2026-12-21 12:00:00', NULL, NULL);
    """)
    tracker = load(hamster.read_database(connection.serialize()))
    connection.close()
    assert [p.name for p in tracker.projects] == ["Coding", "Rest"]
    assert times(tracker) == [(T0, T0 + HOUR), (T0 + HOUR, T0 + 2 * HOUR)]


@pytest.mark.parametrize(
    ("read", "data"),
    [
        (hamster.read_xml, b"<html/>"),
        (hamster.read_xml, b"<activities>"),
        (hamster.read_xml, b'<activities><activity name="A"/></activities>'),
        (hamster.read_tsv, "a\tb\tc\td\te\tf\tg\nx\tsoon\tlater\t1\t\t\t\n"),
        (hamster.read_database, b"SQLite format 3\0broken"),
    ],
)
def test_malformed(read, data):
    with pytest.raises(ValueError):
        read(data)
