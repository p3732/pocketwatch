# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Backups of the Android app Simple Time Tracker.

Tab-separated lines after the header line; the first field names the row type.
Only activities (`recordType`) and their records map to projects and entries,
other rows are ignored.

    recordType  id  name  icon  colorId  hidden  …
    record      id  typeId  startMs  endMs  comment  …
"""

from datetime import UTC, datetime

from .backup import Backup, Record, clean
from .tracker import Tracker

HEADER = "app simple time tracker"
# a neutral icon of the app
ICON = "ic_category_24px"

# map from and to Simple Time Tracker color palette. In order:
# black, red, pink, purple, deep purple, indigo, blue, light blue, cyan, teal
# green, light green, lime, yellow, amber, orange, deep orange, brown, blue grey
_FROM_STT = (
    "slate", "red", "pink", "purple", "purple", "blue",
    "blue", "blue", "teal", "teal", "green", "green",
    "green", "yellow", "yellow", "orange", "orange", "orange",
    "slate",
)  # fmt: skip
_TO_STT = {
    "blue": 6,
    "teal": 9,
    "green": 10,
    "yellow": 13,
    "orange": 15,
    "red": 1,
    "pink": 2,
    "purple": 3,
    "slate": 18,
}


def _time(milliseconds: str) -> datetime:
    return datetime.fromtimestamp(int(milliseconds) / 1000, UTC).astimezone()


def _milliseconds(time: datetime) -> int:
    return round(time.timestamp() * 1000)


def export(tracker: Tracker) -> str:
    """Projects and finished entries; a running session is left out."""
    lines = [HEADER]
    type_ids = {}
    for number, project in enumerate(tracker.projects, start=1):
        type_ids[project.id] = number
        color = _TO_STT.get(project.color, _TO_STT["slate"])
        # the columns written by the app itself
        fields = [number, clean(project.name), ICON, color, 0, "", "", "", "", "", "", 0, ""]
        lines.append("\t".join(["recordType", *map(str, fields)]))
    entries = (
        e for e in sorted(tracker.entries, key=lambda e: e.start) if e.project_id in type_ids
    )
    for number, entry in enumerate(entries, start=1):
        fields = [
            number,
            type_ids[entry.project_id],
            _milliseconds(entry.start),
            _milliseconds(entry.end),
            "",
            "",
        ]
        lines.append("\t".join(["record", *map(str, fields)]))
    return "\n".join(lines) + "\n"


def read(text: str) -> Backup:
    """Raises ValueError if malformed."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != HEADER:
        raise ValueError("not a Simple Time Tracker backup")
    names: dict[str, str] = {}
    colors: dict[str, str] = {}
    times: list[tuple[str, datetime, datetime]] = []
    try:
        for line in lines[1:]:
            parts = line.split("\t")
            if parts[0] == "recordType" and len(parts) > 4:
                name = clean(parts[2])
                if name:
                    color_id = int(parts[4]) if parts[4].isdigit() else -1
                    color = _FROM_STT[color_id] if 0 <= color_id < len(_FROM_STT) else ""
                    names[parts[1]] = name
                    colors.setdefault(name, color)
            elif parts[0] == "record" and len(parts) > 4:
                times.append((parts[2], _time(parts[3]), _time(parts[4])))
    except (ValueError, OverflowError, OSError) as error:
        raise ValueError(f"malformed backup: {error}") from error
    records = [Record(names[id_], start, end) for id_, start, end in times if id_ in names]
    return Backup(records, projects=colors)
