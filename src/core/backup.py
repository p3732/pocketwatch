# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Times from other apps, and merging them into a tracker."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, tzinfo

from .tracker import Project, Tracker


@dataclass(frozen=True)
class Record:
    project: str
    # naive if without UTC offset
    start: datetime
    end: datetime
    # client or category
    group: str = ""


@dataclass
class Backup:
    records: list[Record]
    # only if dates are ambiguous
    month_first: list[Record] | None = None
    # name → color or "", with or without records
    projects: dict[str, str] = field(default_factory=dict)

    @property
    def needs_zone(self) -> bool:
        return any(r.start.tzinfo is None or r.end.tzinfo is None for r in self.records)


@dataclass(frozen=True)
class ImportResult:
    projects: int
    entries: int


def clean(text: str | None) -> str:
    return " ".join((text or "").split())


def _local_span(record: Record, zone: tzinfo | None) -> tuple[datetime, datetime]:

    def aware(time: datetime) -> datetime:
        if time.tzinfo is None and zone is not None:
            time = time.replace(tzinfo=zone)
        return time.astimezone()

    start, end = aware(record.start), aware(record.end)
    if end <= start and record.end.tzinfo is None:
        # maybe in the repeated hour when DST ends
        end = aware(record.end.replace(fold=1))
    return start, end


def _project_names(records: Iterable[Record], unnamed: str) -> dict[tuple[str, str], str]:
    """By (project, group); includes the group if ambiguous."""
    groups: dict[str, set[str]] = {}
    for record in records:
        groups.setdefault(record.project.casefold(), set()).add(record.group.casefold())
    return {
        (r.project, r.group): f"{r.project} ({r.group})"
        if r.project and r.group and len(groups[r.project.casefold()]) > 1
        else r.project or unnamed
        for r in records
    }


def merge_into(
    tracker: Tracker,
    backup: Backup,
    zone: tzinfo | None = None,
    month_first: bool = False,
    unnamed: str = "No Project",
) -> ImportResult:
    """Reuses projects by name, skips known entries.

    `zone`: of naive times, None is the system's.
    Raises ValueError before any change if times are out of range.
    """
    records = backup.records
    if month_first and backup.month_first is not None:
        records = backup.month_first
    try:
        spans = [_local_span(r, zone) for r in records]
    except (OverflowError, OSError) as error:
        raise ValueError(f"time out of range: {error}") from error

    by_name = {p.name.casefold(): p for p in tracker.projects}
    old_projects = len(tracker.projects)

    def project(name: str, color: str = "") -> Project:
        key = name.casefold()
        if key not in by_name:
            by_name[key] = tracker.add_project(name, color or tracker.least_used_color())
        return by_name[key]

    for name, color in backup.projects.items():
        project(name, color)

    def key(project_id: str, start: datetime, end: datetime) -> tuple[str, int, int]:
        # most formats lack fractions of seconds
        return project_id, int(start.timestamp()), int(end.timestamp())

    names = _project_names(records, unnamed)
    known = {key(e.project_id, e.start, e.end) for e in tracker.entries}
    new = []
    for record, (start, end) in zip(records, spans, strict=True):
        if not start < end:
            continue
        project_id = project(names[record.project, record.group]).id
        entry_key = key(project_id, start, end)
        if entry_key not in known:
            known.add(entry_key)
            new.append((project_id, start, end))
    tracker.add_entries(new)
    return ImportResult(len(tracker.projects) - old_projects, len(new))
