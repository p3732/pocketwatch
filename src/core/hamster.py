# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Database and reports of the GNOME time tracker Hamster.

Activities map to projects; times have no UTC offset.
"""

import csv
import io
import sqlite3
from contextlib import closing
from datetime import datetime
from xml.etree import ElementTree

from .backup import Backup, Record, clean

DATABASE_MAGIC = b"SQLite format 3\0"

_RUNNING_ENDS = ("", "None")

_QUERY = """
    SELECT activities.name, categories.name, facts.start_time, facts.end_time
    FROM facts
    JOIN activities ON activities.id = facts.activity_id
    LEFT JOIN categories ON categories.id = activities.category_id
    WHERE facts.end_time IS NOT NULL
"""


def _record(name: str | None, category: str | None, start: str, end: str) -> Record:
    return Record(
        clean(name), datetime.fromisoformat(start), datetime.fromisoformat(end), clean(category)
    )


def read_database(data: bytes) -> Backup:
    """Raises ValueError if malformed."""
    try:
        with closing(sqlite3.connect(":memory:")) as connection:
            connection.deserialize(data)
            return Backup([_record(*row) for row in connection.execute(_QUERY)])
    except (sqlite3.Error, TypeError) as error:
        raise ValueError(f"no Hamster database: {error}") from error


def read_xml(data: bytes) -> Backup:
    """Raises ValueError if malformed."""
    try:
        root = ElementTree.fromstring(data)
        if root.tag != "activities":
            raise ValueError("no Hamster report")
        return Backup(
            [
                _record(a.get("name"), a.get("category"), a.attrib["start_time"], end)
                for a in root.iter("activity")
                if (end := a.attrib["end_time"]) not in _RUNNING_ENDS
            ]
        )
    except (ElementTree.ParseError, KeyError) as error:
        raise ValueError(f"malformed Hamster report: {error}") from error


def is_tsv(first_line: str) -> bool:
    """By column count, as the names are translated."""
    names = first_line.strip().casefold().split("\t")
    return len(names) == 7 and "project" not in names


def read_tsv(text: str) -> Backup:
    """Raises ValueError if malformed."""
    records = []
    try:
        # activity, start, end, minutes, category, description, tags
        for row in list(csv.reader(io.StringIO(text, newline=""), "excel-tab"))[1:]:
            if row and row[2] not in _RUNNING_ENDS:
                records.append(_record(row[0], row[4], row[1], row[2]))
    except (csv.Error, IndexError) as error:
        raise ValueError(f"malformed Hamster report: {error}") from error
    return Backup(records)
