# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""The app's tracker: saved after changes, ticking while it runs."""

from datetime import datetime, tzinfo
from pathlib import Path

from gi.repository import GLib, GObject

from ..core import storage
from ..core.backup import Backup, ImportResult, merge_into
from ..core.tracker import COLORS, Entry, Project, Tracker, local_now

# checkpoints while running
CHECKPOINT_SECONDS = 60
# changes in quick succession share one save
SAVE_DELAY_MS = 1000


def data_path() -> Path:
    return Path(GLib.get_user_data_dir()) / "pocketwatch" / "tracker.json"


class Session(GObject.Object):
    """Signals: `changed` after every change, `tick` every second while running."""

    __gsignals__ = {  # noqa: RUF012  (read by PyGObject from the class)
        "changed": (GObject.SignalFlags.RUN_FIRST, None, ()),
        "tick": (GObject.SignalFlags.RUN_FIRST, None, ()),
    }

    def __init__(self, path: Path | None = None):
        super().__init__()
        self.path = path or data_path()
        self._save_id = 0
        first_start = not self.path.exists()
        try:
            self.tracker = storage.load(self.path)
        except (OSError, ValueError) as error:
            # keep the unreadable file, start afresh
            print(f"Pocketwatch: cannot read {self.path}: {error}")
            self._backup_unreadable()
            self.tracker = Tracker()
        if first_start:
            self.tracker.add_project(_("General"), COLORS[0])
            self.save()
        self._tick_id = 0
        self._ticks = 0
        self._update_ticking()

    # projects

    def add_project(self, name: str, color: str) -> Project:
        project = self.tracker.add_project(name, color)
        self._changed()
        return project

    def update_project(self, project_id: str, name: str | None = None, color: str | None = None):
        self.tracker.update_project(project_id, name, color)
        self._changed()

    def remove_project(self, project_id: str) -> None:
        self.tracker.remove_project(project_id, local_now())
        self._changed()

    def add_entry(self, project_id: str, start: datetime, end: datetime) -> Entry:
        """Raises ValueError unless start < end."""
        entry = self.tracker.add_entry(project_id, start, end)
        self._changed()
        return entry

    def replace_entry(self, entry: Entry, start: datetime, end: datetime) -> Entry:
        """Raises ValueError unless start < end."""
        new = self.tracker.replace_entry(entry, start, end)
        self._changed()
        return new

    def remove_entry(self, entry: Entry) -> None:
        self.tracker.remove_entry(entry)
        self._changed()

    def import_backup(
        self, backup: Backup, zone: tzinfo | None = None, month_first: bool = False
    ) -> ImportResult:
        """See `merge_into`."""
        result = merge_into(self.tracker, backup, zone, month_first, unnamed=_("No Project"))
        if result.projects or result.entries:
            self._changed()
        return result

    # tracking

    def toggle(self, project_id: str) -> None:
        self.tracker.toggle(project_id, local_now())
        self._changed()

    def start_or_stop(self) -> None:
        if self.tracker.running:
            self.tracker.stop(local_now())
        else:
            self.tracker.start_last(local_now())
        self._changed()

    def stop(self) -> None:
        if self.tracker.running:
            self.tracker.stop(local_now())
            self._changed()

    def save(self) -> None:
        """Now, including any pending save."""
        if self._save_id:
            GLib.source_remove(self._save_id)
            self._save_id = 0
        try:
            storage.save(self.path, self.tracker, local_now())
        except OSError as error:
            print(f"Pocketwatch: cannot save {self.path}: {error}")

    # internals

    def _changed(self) -> None:
        self._update_ticking()
        self.emit("changed")
        if not self._save_id:
            self._save_id = GLib.timeout_add(SAVE_DELAY_MS, self._on_save_due)

    def _on_save_due(self) -> bool:
        self._save_id = 0
        self.save()
        return GLib.SOURCE_REMOVE

    def _update_ticking(self) -> None:
        # restarted on changes: ticks follow the latest start
        if self._tick_id:
            GLib.source_remove(self._tick_id)
            self._tick_id = 0
        if self.tracker.running:
            self._ticks = 0
            self._tick_id = GLib.timeout_add(1000, self._on_tick)

    def _on_tick(self) -> bool:
        self._ticks += 1
        if self._ticks % CHECKPOINT_SECONDS == 0:
            self.save()
        self.emit("tick")
        return GLib.SOURCE_CONTINUE

    def _backup_unreadable(self) -> None:
        """Without replacing earlier backups."""
        stamp = local_now().strftime("%Y%m%d-%H%M%S")
        try:
            self.path.replace(self.path.with_suffix(f".unreadable-{stamp}.json"))
        except OSError as error:
            print(f"Pocketwatch: cannot keep {self.path}: {error}")
