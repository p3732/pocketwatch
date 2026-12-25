# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Asks for an imported file's time zone and date format."""

from collections.abc import Callable
from datetime import tzinfo
from zoneinfo import ZoneInfo, available_timezones

from gi.repository import Adw, Gtk

from ..core.backup import Backup
from . import dates
from .session import Session


def run_import(
    session: Session,
    backup: Backup,
    notify: Callable[[str], None],
    zone: tzinfo | None = None,
    month_first: bool = False,
) -> None:
    try:
        imported = session.import_backup(backup, zone, month_first)
    except ValueError as error:
        print(f"Pocketwatch: cannot import: {error}")
        notify(_("Can’t import: unsupported file"))
        return
    if not imported.projects and not imported.entries:
        notify(_("Nothing new to import"))
    else:
        notify(
            ngettext("Imported {count} entry", "Imported {count} entries", imported.entries).format(
                count=imported.entries
            )
        )


def zone_names() -> list[str]:
    """Without aliases like "EST" or "Etc/GMT+5"."""
    regions = (
        "Africa", "America", "Antarctica", "Arctic", "Asia", "Atlantic", "Australia",
        "Europe", "Indian", "Pacific",
    )  # fmt: skip
    return ["UTC", *sorted(z for z in available_timezones() if z.split("/")[0] in regions)]


@Gtk.Template(resource_path="/io/github/p3732/pocketwatch/ui/import_dialog.ui")
class ImportDialog(Adw.Dialog):
    __gtype_name__ = "PocketwatchImportDialog"

    date_row = Gtk.Template.Child()
    zone_row = Gtk.Template.Child()

    def __init__(self, session: Session, backup: Backup, notify: Callable[[str], None]):
        super().__init__()
        self._session = session
        self._backup = backup
        self._notify = notify
        self._zones = zone_names()
        self.date_row.set_visible(backup.month_first is not None)
        self.date_row.set_selected(int(dates.month_first()))
        self.zone_row.set_visible(backup.needs_zone)
        names = [name.replace("_", " ") for name in self._zones]
        self.zone_row.set_model(Gtk.StringList.new([_("System Time Zone"), *names]))

    @Gtk.Template.Callback()
    def on_import_clicked(self, *_args) -> None:
        index = self.zone_row.get_selected()
        zone = ZoneInfo(self._zones[index - 1]) if 0 < index <= len(self._zones) else None
        self.close()
        run_import(
            self._session, self._backup, self._notify, zone, self.date_row.get_selected() == 1
        )
