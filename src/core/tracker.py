# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Projects and the tracking session, free of UI code.

A session tracks one or more projects, each with an open interval;
finishing a project closes its interval into an entry.

Times are aware datetimes; days are local days.
"""

import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

# libadwaita accent colors (Adw.AccentColor), in order
COLORS = ("blue", "teal", "green", "yellow", "orange", "red", "pink", "purple", "slate")


def local_now() -> datetime:
    return datetime.now().astimezone()


@dataclass
class Project:
    name: str
    color: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex)


@dataclass(frozen=True)
class Entry:
    project_id: str
    start: datetime
    end: datetime


def _overlap(start: datetime, end: datetime, since: datetime) -> timedelta:
    return max(end - max(start, since), timedelta())


Interval = tuple[datetime, datetime]


def day_start(day: date) -> datetime:
    """Local midnight, with the UTC offset in effect then (DST)."""
    return datetime.combine(day, time()).astimezone()


def week_start(day: date, first_weekday: int = 0) -> date:
    """`first_weekday`: 0 is Monday, 6 Sunday."""
    return day - timedelta(days=(day.weekday() - first_weekday) % 7)


class Tracker:
    def __init__(self) -> None:
        self.projects: list[Project] = []
        self.entries: list[Entry] = []
        # id → start of the open interval
        self.tracked: dict[str, datetime] = {}
        self.started_at: datetime | None = None
        # projects of the last session, for restarting
        self.last_tracked: list[str] = []
        self._today_cache: tuple[date, int, dict[str, timedelta]] | None = None
        self._revision = 0

    # projects

    def project(self, project_id: str) -> Project | None:
        return next((p for p in self.projects if p.id == project_id), None)

    def least_used_color(self) -> str:
        used = [p.color for p in self.projects]
        return min(COLORS, key=used.count)

    def add_project(self, name: str, color: str) -> Project:
        project = Project(name.strip(), color)
        self.projects.append(project)
        return project

    def update_project(self, project_id: str, name: str | None = None, color: str | None = None):
        project = self.project(project_id)
        if project is None:
            return
        if name is not None and name.strip():
            project.name = name.strip()
        if color is not None:
            project.color = color

    def remove_project(self, project_id: str, now: datetime) -> None:
        """With its tracked time."""
        project = self.project(project_id)
        if project is None:
            return
        self.finish(project_id, now)
        self.projects.remove(project)
        self.entries = [e for e in self.entries if e.project_id != project_id]
        if project_id in self.last_tracked:
            self.last_tracked.remove(project_id)
        self._revision += 1

    # session

    @property
    def running(self) -> bool:
        return bool(self.tracked)

    def is_tracked(self, project_id: str) -> bool:
        return project_id in self.tracked

    def tracked_projects(self) -> list[Project]:
        return [p for p in self.projects if p.id in self.tracked]

    def startable_projects(self) -> list[Project]:
        """Tracked projects, else those of the last session."""
        if self.tracked:
            return self.tracked_projects()
        return [p for p in self.projects if p.id in self.last_tracked]

    def toggle(self, project_id: str, now: datetime) -> None:
        if project_id in self.tracked:
            self.finish(project_id, now)
        else:
            self.start(project_id, now)

    def start(self, project_id: str, now: datetime) -> None:
        """Begins a session if none runs."""
        if project_id in self.tracked or self.project(project_id) is None:
            return
        if not self.tracked:
            self.started_at = now
        self.tracked[project_id] = now

    def finish(self, project_id: str, now: datetime) -> None:
        """The last one ends the session."""
        if project_id not in self.tracked:
            return
        self._close(project_id, now)
        del self.tracked[project_id]
        if not self.tracked:
            self._end([project_id])

    def start_last(self, now: datetime) -> None:
        """Without a session, tracks the last session's projects again."""
        for project in [] if self.tracked else self.startable_projects():
            self.start(project.id, now)

    def stop(self, now: datetime) -> None:
        if not self.tracked:
            return
        ids = list(self.tracked)
        for project_id in ids:
            self._close(project_id, now)
        self.tracked.clear()
        self._end(ids)

    def session_time(self, now: datetime) -> timedelta:
        if self.started_at is None:
            return timedelta()
        return max(now - self.started_at, timedelta())

    def today(self, project_id: str, now: datetime) -> timedelta:
        """Since local midnight."""
        since = day_start(now.astimezone().date())
        total = self._closed_today(since).get(project_id, timedelta())
        start = self.tracked.get(project_id)
        if start is not None:
            total += _overlap(start, now, since)
        return total

    def entries_between(self, since: datetime, until: datetime, project_id: str) -> list[Entry]:
        """The project's entries overlapping the time frame, by start."""
        overlapping = (
            e
            for e in self.entries
            if e.project_id == project_id and e.end > since and e.start < until
        )
        return sorted(overlapping, key=lambda e: e.start)

    def add_entry(self, project_id: str, start: datetime, end: datetime) -> Entry:
        """Raises ValueError unless start < end."""
        if not start < end:
            raise ValueError("start must be before end")
        entry = Entry(project_id, start, end)
        self.entries.append(entry)
        self.entries.sort(key=lambda e: e.start)
        self._revision += 1
        return entry

    def add_entries(self, entries: Iterable[tuple[str, datetime, datetime]]) -> None:
        """Add multiple in the form (project id, start, end)"""
        self.entries += [Entry(*entry) for entry in entries]
        self.entries.sort(key=lambda e: e.start)
        self._revision += 1

    def replace_entry(self, old: Entry, start: datetime, end: datetime) -> Entry:
        """Raises ValueError unless start < end."""
        if not start < end:
            raise ValueError("start must be before end")
        new = Entry(old.project_id, start, end)
        self.entries[self.entries.index(old)] = new
        self.entries.sort(key=lambda e: e.start)
        self._revision += 1
        return new

    def remove_entry(self, entry: Entry) -> None:
        self.entries.remove(entry)
        self._revision += 1

    def last_intervals(self) -> dict[str, tuple[datetime, datetime | None]]:
        """Per project: the running interval (end None), else the latest entry;
        never tracked projects are left out."""
        latest: dict[str, Entry] = {}
        for entry in self.entries:
            if entry.project_id not in latest or entry.end > latest[entry.project_id].end:
                latest[entry.project_id] = entry
        result: dict[str, tuple[datetime, datetime | None]] = {
            pid: (e.start, e.end) for pid, e in latest.items()
        }
        result.update((pid, (start, None)) for pid, start in self.tracked.items())
        return result

    def intervals(
        self, since: datetime, until: datetime, now: datetime
    ) -> dict[str, list[Interval]]:
        """Per project (in project order): tracked intervals clipped to the time
        frame, touching ones merged; projects without any are left out."""
        spans: dict[str, list[Interval]] = {}
        items = [(e.project_id, e.start, e.end) for e in self.entries]
        items += [(pid, start, now) for pid, start in self.tracked.items()]
        for project_id, start, end in items:
            start, end = max(start, since), min(end, until)
            if end > start:
                spans.setdefault(project_id, []).append((start, end))
        result = {}
        for project in self.projects:
            merged: list[Interval] = []
            for start, end in sorted(spans.get(project.id, [])):
                if merged and start <= merged[-1][1]:
                    merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
                else:
                    merged.append((start, end))
            if merged:
                result[project.id] = merged
        return result

    def recover(self, checkpoint: datetime) -> None:
        """After an unclean exit: stop at the last checkpoint."""
        if self.tracked:
            self.stop(max(checkpoint, *self.tracked.values()))

    # internals

    def _end(self, ids: list[str]) -> None:
        self.started_at = None
        self.last_tracked = ids

    def _close(self, project_id: str, now: datetime) -> None:
        start = self.tracked[project_id]
        if now > start:
            self.entries.append(Entry(project_id, start, now))
            self._revision += 1

    def _closed_today(self, since: datetime) -> dict[str, timedelta]:
        key = (since.date(), self._revision)
        if self._today_cache is None or self._today_cache[:2] != key:
            totals: dict[str, timedelta] = {}
            for entry in self.entries:
                if entry.end > since:
                    totals[entry.project_id] = totals.get(entry.project_id, timedelta()) + _overlap(
                        entry.start, entry.end, since
                    )
            self._today_cache = (*key, totals)
        return self._today_cache[2]
