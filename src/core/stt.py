# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Backups of the Android app Simple Time Tracker.

Tab-separated lines after the header line; the first field names the row type.
Only activities (`recordType`) and their records map to projects and entries,
other rows are ignored.

    recordType  id  name  icon  colorId  hidden  …
    record      id  typeId  startMs  endMs  comment  …
"""

from dataclasses import dataclass
from datetime import UTC, datetime

from .tracker import Entry, Tracker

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


@dataclass(frozen=True)
class ImportResult:
    projects: int
    entries: int


def _clean(text: str) -> str:
    return " ".join(text.split())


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
        fields = [number, _clean(project.name), ICON, color, 0, "", "", "", "", "", "", 0, ""]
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


def import_into(tracker: Tracker, text: str) -> ImportResult:
    """Maps STT activities -> projects, reusing matching names.
    Raises ValueError if backup can't be parsed.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != HEADER:
        raise ValueError("not a Simple Time Tracker backup")
    types: dict[str, tuple[str, str]] = {}
    records: list[tuple[str, datetime, datetime]] = []
    try:
        for line in lines[1:]:
            parts = line.split("\t")
            if parts[0] == "recordType" and len(parts) > 4:
                name = _clean(parts[2])
                if name:
                    color_id = int(parts[4]) if parts[4].isdigit() else -1
                    color = _FROM_STT[color_id] if 0 <= color_id < len(_FROM_STT) else ""
                    types[parts[1]] = (name, color)
            elif parts[0] == "record" and len(parts) > 4:
                start, end = _time(parts[3]), _time(parts[4])
                if start < end:
                    records.append((parts[2], start, end))
    except (ValueError, OverflowError, OSError) as error:
        raise ValueError(f"malformed backup: {error}") from error

    by_name = {p.name.casefold(): p for p in tracker.projects}
    project_ids: dict[str, str] = {}
    new_projects = 0
    for type_id, (name, color) in types.items():
        project = by_name.get(name.casefold())
        if project is None:
            project = tracker.add_project(name, color or tracker.least_used_color())
            by_name[name.casefold()] = project
            new_projects += 1
        project_ids[type_id] = project.id

    existing = set(tracker.entries)
    new_entries = 0
    for type_id, start, end in records:
        project_id = project_ids.get(type_id)
        if project_id is None:
            continue
        entry = Entry(project_id, start, end)
        if entry not in existing:
            tracker.add_entry(project_id, start, end)
            existing.add(entry)
            new_entries += 1
    return ImportResult(new_projects, new_entries)
