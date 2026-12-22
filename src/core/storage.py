# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Tracker state as JSON.

Each save holds a checkpoint; a session left running at exit ends there.
"""

import json
import os
from datetime import datetime
from pathlib import Path

from .tracker import COLORS, Entry, Project, Tracker

VERSION = 1


def to_dict(tracker: Tracker, now: datetime) -> dict:
    return {
        "version": VERSION,
        "checkpoint": now.isoformat(),
        "projects": [{"id": p.id, "name": p.name, "color": p.color} for p in tracker.projects],
        "entries": [
            {"project": e.project_id, "start": e.start.isoformat(), "end": e.end.isoformat()}
            for e in tracker.entries
        ],
        "session": {
            "tracked": {pid: start.isoformat() for pid, start in tracker.tracked.items()},
            "started_at": tracker.started_at.isoformat() if tracker.started_at else None,
            "last_tracked": tracker.last_tracked,
        },
    }


def _time(text: str | None) -> datetime | None:
    if not text:
        return None
    time = datetime.fromisoformat(text)
    if time.tzinfo is None:
        raise ValueError(f"time without UTC offset: {text}")
    return time


def _text(value) -> str:
    if not isinstance(value, str):
        raise TypeError(f"no text: {value!r}")
    return value


def from_dict(data: dict) -> Tracker:
    """Malformed data raises ValueError, TypeError, KeyError or AttributeError."""
    if data.get("version", VERSION) > VERSION:
        raise ValueError(f"written by a newer version: {data['version']}")
    tracker = Tracker()
    for item in data.get("projects", []):
        color = item.get("color") if item.get("color") in COLORS else COLORS[0]
        tracker.projects.append(Project(_text(item["name"]), color, _text(item["id"])))
    ids = {p.id for p in tracker.projects}
    tracker.entries = [
        Entry(item["project"], _time(item["start"]), _time(item["end"]))
        for item in data.get("entries", [])
        if item.get("project") in ids
    ]
    session = data.get("session", {})
    # drops paused projects of older versions
    tracker.tracked = {
        pid: _time(start)
        for pid, start in session.get("tracked", {}).items()
        if pid in ids and start is not None
    }
    tracker.last_tracked = [pid for pid in session.get("last_tracked", []) if pid in ids]
    if tracker.tracked:
        tracker.started_at = _time(session.get("started_at")) or min(tracker.tracked.values())
    checkpoint = _time(data.get("checkpoint"))
    if checkpoint is not None:
        tracker.recover(checkpoint)
    return tracker


def load(path: Path) -> Tracker:
    """The saved tracker, or an empty one.

    Raises OSError if unreadable, ValueError if malformed.
    """
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError:
        return Tracker()
    try:
        return from_dict(data)
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ValueError(f"unexpected content: {error!r}") from error


def save(path: Path, tracker: Tracker, now: datetime) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with open(temporary, "w", encoding="utf-8") as file:
        json.dump(to_dict(tracker, now), file, indent=1)
        # on disk before the rename: a crash leaves either file whole
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)
