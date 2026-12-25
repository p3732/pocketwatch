# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""File dialogs for importing and exporting times."""

from collections.abc import Callable

from gi.repository import Gio, GLib, Gtk

from ..core import csv_files, formats, stt
from ..core.tracker import local_now
from .import_dialog import ImportDialog, run_import
from .session import Session

Notify = Callable[[str], None]


def _filters(*named_patterns: tuple[str, list[str]]) -> Gio.ListStore:
    store = Gio.ListStore.new(Gtk.FileFilter)
    for name, patterns in [*named_patterns, (_("All Files"), ["*"])]:
        file_filter = Gtk.FileFilter(name=name)
        for pattern in patterns:
            file_filter.add_pattern(pattern)
        store.append(file_filter)
    return store


def import_file(parent: Gtk.Window, session: Session, notify: Notify) -> None:
    supported = (_("Time Tracker Files"), ["*.csv", "*.tsv", "*.backup", "*.xml", "*.db"])
    dialog = Gtk.FileDialog(title=_("Import"), filters=_filters(supported))

    def on_chosen(_dialog, result) -> None:
        try:
            file = dialog.open_finish(result)
        except GLib.Error:
            return  # cancelled
        try:
            _ok, contents, _etag = file.load_contents(None)
            backup = formats.read(contents)
        except (GLib.Error, ValueError) as error:
            print(f"Pocketwatch: cannot import {file.get_parse_name()}: {error}")
            notify(_("Can’t import: unsupported file"))
            return
        if backup.needs_zone or backup.month_first is not None:
            ImportDialog(session, backup, notify).present(parent)
        else:
            run_import(session, backup, notify)

    dialog.open(parent, None, on_chosen)


def export_csv(parent: Gtk.Window, session: Session, notify: Notify) -> None:
    name = local_now().strftime("pocketwatch_%Y-%m-%d.csv")
    filters = _filters((_("CSV Files"), ["*.csv"]))
    _export(parent, name, filters, lambda: csv_files.export(session.tracker), notify)


def export_stt(parent: Gtk.Window, session: Session, notify: Notify) -> None:
    # the app's own naming
    name = local_now().strftime("stt_%Y%m%d_%H%M%S.backup")
    filters = _filters((_("Simple Time Tracker Backups"), ["*.backup"]))
    _export(parent, name, filters, lambda: stt.export(session.tracker), notify)


def _export(
    parent: Gtk.Window,
    name: str,
    filters: Gio.ListStore,
    contents: Callable[[], str],
    notify: Notify,
) -> None:
    dialog = Gtk.FileDialog(title=_("Export"), initial_name=name, filters=filters)

    def on_chosen(_dialog, result) -> None:
        try:
            file = dialog.save_finish(result)
        except GLib.Error:
            return  # cancelled
        try:
            file.replace_contents(
                contents().encode("utf-8"), None, False, Gio.FileCreateFlags.NONE, None
            )
        except GLib.Error as error:
            print(f"Pocketwatch: cannot export to {file.get_parse_name()}: {error}")
            notify(_("Can’t export"))
            return
        notify(_("Exported"))

    dialog.save(parent, None, on_chosen)
