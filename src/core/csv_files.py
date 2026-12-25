# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Pocketwatch's CSV files: project, start and end, as ISO 8601.

Columns are found by name, others ignored.
"""

import csv
import io
from datetime import datetime

from .backup import Backup, Record, clean
from .tracker import Tracker

HEADER = ("project", "start", "end")


def export(tracker: Tracker) -> str:
    """Finished entries, by start."""
    names = {p.id: p.name for p in tracker.projects}
    file = io.StringIO(newline="")
    writer = csv.writer(file)
    writer.writerow(HEADER)
    for entry in sorted(tracker.entries, key=lambda e: e.start):
        if entry.project_id in names:
            times = (t.isoformat(timespec="seconds") for t in (entry.start, entry.end))
            writer.writerow([names[entry.project_id], *times])
    return file.getvalue()


def read(text: str) -> Backup:
    """Raises ValueError if unknown or malformed."""
    first_line = text.partition("\n")[0]
    delimiter = max(",;\t", key=first_line.count)
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
    except csv.Error as error:
        raise ValueError(f"malformed CSV: {error}") from error
    columns = {name.strip().casefold(): i for i, name in enumerate(rows[0])} if rows else {}
    if not columns.keys() >= set(HEADER):
        raise ValueError("unknown CSV columns")

    records = []
    for number, row in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        cells = {name: row[i].strip() for name, i in columns.items() if i < len(row)}
        try:
            project, start, end = (cells[name] for name in HEADER)
        except KeyError as error:
            raise ValueError(f"row {number} has no {error} cell") from error
        # no end while running
        if start and end:
            records.append(
                Record(clean(project), datetime.fromisoformat(start), datetime.fromisoformat(end))
            )
    return Backup(records)
