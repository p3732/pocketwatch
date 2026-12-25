# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Importing and exporting Simple Time Tracker backup files."""

from collections.abc import Callable

from gi.repository import Gio, GLib, Gtk

from ..core import stt
from ..core.tracker import local_now
from .session import Session

Notify = Callable[[str], None]


def _filters() -> Gio.ListStore:
    backups = Gtk.FileFilter(name=_("Simple Time Tracker Backups"))
    backups.add_pattern("*.backup")
    everything = Gtk.FileFilter(name=_("All Files"))
    everything.add_pattern("*")
    store = Gio.ListStore.new(Gtk.FileFilter)
    store.append(backups)
    store.append(everything)
    return store


def import_file(parent: Gtk.Window, session: Session, notify: Notify) -> None:
    dialog = Gtk.FileDialog(title=_("Import From Simple Time Tracker"), filters=_filters())

    def on_chosen(_dialog, result) -> None:
        try:
            file = dialog.open_finish(result)
        except GLib.Error:
            return  # cancelled
        try:
            _ok, contents, _etag = file.load_contents(None)
            imported = session.import_backup(stt.read(contents.decode("utf-8")))
        except (GLib.Error, UnicodeDecodeError, ValueError) as error:
            print(f"Pocketwatch: cannot import {file.get_parse_name()}: {error}")
            notify(_("Can’t import: not a Simple Time Tracker backup"))
            return
        if not imported.projects and not imported.entries:
            notify(_("Nothing new to import"))
        else:
            notify(
                ngettext(
                    "Imported {count} entry", "Imported {count} entries", imported.entries
                ).format(count=imported.entries)
            )

    dialog.open(parent, None, on_chosen)


def export_file(parent: Gtk.Window, session: Session, notify: Notify) -> None:
    # the app's own naming
    name = local_now().strftime("stt_%Y%m%d_%H%M%S.backup")
    dialog = Gtk.FileDialog(
        title=_("Export to Simple Time Tracker"), initial_name=name, filters=_filters()
    )

    def on_chosen(_dialog, result) -> None:
        try:
            file = dialog.save_finish(result)
        except GLib.Error:
            return  # cancelled
        contents = stt.export(session.tracker).encode("utf-8")
        try:
            file.replace_contents(contents, None, False, Gio.FileCreateFlags.NONE, None)
        except GLib.Error as error:
            print(f"Pocketwatch: cannot export to {file.get_parse_name()}: {error}")
            notify(_("Can’t export"))
            return
        notify(_("Exported"))

    dialog.save(parent, None, on_chosen)
