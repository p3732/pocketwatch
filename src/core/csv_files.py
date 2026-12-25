# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""CSV files: Pocketwatch's own, and detailed reports of Toggl Track and Clockify.

Columns are found by name, others ignored.

    own      project, start, end  (ISO 8601)
    reports  Project, Client, Start date, Start time, End date, End time
             (formats depend on the user's settings)
"""

import csv
import io
import re
from datetime import datetime

from .backup import Backup, Record, clean
from .tracker import Tracker

HEADER = ("project", "start", "end")
_REPORT_HEADER = ("project", "start date", "start time", "end date", "end time")

_TIME = re.compile(
    r"(\d{1,4})([-/.])(\d{1,2})\2(\d{1,4}),?\s+"
    r"(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(?:([ap])\.?m\.?)?",
    re.IGNORECASE,
)
_MERIDIEM = re.compile(r"[ap]\.?m\.?$", re.IGNORECASE)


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


def _time(text: str, month_first: bool) -> datetime:
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        pass
    match = _TIME.fullmatch(text)
    if match is None:
        raise ValueError(f"unknown time format: {text!r}")
    first, separator, second, third, hour, minute, seconds, meridiem = match.groups()
    if len(first) == 4:
        year, month, day = first, second, third
    # dotted dates start with the day
    elif month_first and separator != ".":
        month, day, year = first, second, third
    else:
        day, month, year = first, second, third
    hour = int(hour)
    if meridiem:
        if not 1 <= hour <= 12:
            raise ValueError(f"unknown time format: {text!r}")
        hour = hour % 12 + (12 if meridiem in "pP" else 0)
    century = 2000 if len(year) == 2 else 0
    return datetime(century + int(year), int(month), int(day), hour, int(minute), int(seconds or 0))


def read(text: str) -> Backup:
    """Raises ValueError if unknown or malformed."""
    first_line = text.partition("\n")[0]
    delimiter = max(",;\t", key=first_line.count)
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
    except csv.Error as error:
        raise ValueError(f"malformed CSV: {error}") from error
    columns = {name.strip().casefold(): i for i, name in enumerate(rows[0])} if rows else {}
    if columns.keys() >= set(HEADER):
        start_columns, end_columns = ["start"], ["end"]
    elif columns.keys() >= set(_REPORT_HEADER):
        start_columns, end_columns = ["start date", "start time"], ["end date", "end time"]
    else:
        raise ValueError("unknown CSV columns")

    # project, group, start, end
    fields: list[tuple[str, str, str, str]] = []
    for number, row in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        cells = {name: row[i].strip() for name, i in columns.items() if i < len(row)}
        try:
            start = " ".join(cells[c] for c in start_columns).strip()
            end = " ".join(cells[c] for c in end_columns).strip()
            project = clean(cells["project"])
        except KeyError as error:
            raise ValueError(f"row {number} has no {error} cell") from error
        # no end while running
        if start and end:
            fields.append((project, clean(cells.get("client")), start, end))

    twelve_hours = [bool(_MERIDIEM.search(time)) for row in fields for time in row[2:]]
    if any(twelve_hours) and not all(twelve_hours):
        raise ValueError("both 12 and 24-hour times")

    def records(month_first: bool) -> list[Record]:
        return [
            Record(project, _time(start, month_first), _time(end, month_first), group)
            for project, group, start, end in fields
        ]

    try:
        day_first = records(month_first=False)
    except ValueError:
        return Backup(records(month_first=True))
    try:
        month_first = records(month_first=True)
    except ValueError:
        return Backup(day_first)
    return Backup(day_first, month_first if month_first != day_first else None)
