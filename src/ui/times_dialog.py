# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""A project's times in a time frame, by day: edit, add and delete them."""

from datetime import datetime

from gi.repository import Adw, GLib, Gtk

from ..core.tracker import Entry, local_now
from . import dates, toasts
from .colors import ColorDot  # noqa: F401  (used in times_dialog.blp)
from .entry_page import EntryPage
from .lifetime import connect_weak
from .session import Session


@Gtk.Template(resource_path="/io/github/p3732/pocketwatch/ui/times_dialog.ui")
class TimesDialog(Adw.Dialog):
    __gtype_name__ = "PocketwatchTimesDialog"

    toast_overlay = Gtk.Template.Child()
    navigation_view = Gtk.Template.Child()
    project_row = Gtk.Template.Child()
    project_dot = Gtk.Template.Child()
    viewport = Gtk.Template.Child()
    stack = Gtk.Template.Child()
    sections = Gtk.Template.Child()

    def __init__(
        self,
        session: Session,
        since: datetime,
        until: datetime,
        project_id: str | None = None,
        adding: bool = False,
    ):
        super().__init__()
        self.session = session
        self._since, self._until = since, until
        self._rows: dict[Entry, Adw.ActionRow] = {}
        self._toast: Adw.Toast | None = None
        # the combo row reports changes while it is set up
        self._ready = False
        self._ids = [p.id for p in session.tracker.projects]
        self.project_row.set_model(Gtk.StringList.new([p.name for p in session.tracker.projects]))
        if project_id in self._ids:
            self.project_row.set_selected(self._ids.index(project_id))
        self._ready = True
        self._load()
        if adding:
            self.on_add_clicked()

    @property
    def project_id(self) -> str | None:
        index = self.project_row.get_selected()
        return self._ids[index] if index < len(self._ids) else None

    def _load(self) -> None:
        if self.project_id is not None:
            self.project_dot.props.color = self.session.tracker.project(self.project_id).color
        while (child := self.sections.get_first_child()) is not None:
            self.sections.remove(child)
        self._rows = {}
        entries = []
        if self.project_id is not None:
            entries = self.session.tracker.entries_between(
                self._since, self._until, self.project_id
            )
        group, day = None, None
        for entry in entries:
            if entry.start.astimezone().date() != day:
                day = entry.start.astimezone().date()
                group = Adw.PreferencesGroup(title=dates.day_text(day, "%A, %-e %B"))
                self.sections.append(group)
            group.add(self._entry_row(entry))
        self.stack.set_visible_child_name("list" if entries else "empty")

    def _entry_row(self, entry: Entry) -> Adw.ActionRow:
        row = Adw.ActionRow(
            title=dates.span_text(entry.start, entry.end), activatable=True, use_markup=False
        )
        delete_button = Gtk.Button(
            icon_name="edit-delete-symbolic",
            tooltip_text=_("Delete Times"),
            valign=Gtk.Align.CENTER,
            css_classes=["flat"],
        )
        delete_button.update_property([Gtk.AccessibleProperty.LABEL], [_("Delete Times")])
        connect_weak(delete_button, "clicked", self._on_delete_clicked, entry)
        row.add_suffix(
            Gtk.Image(
                icon_name="document-edit-symbolic",
                accessible_role=Gtk.AccessibleRole.PRESENTATION,
            )
        )
        row.add_suffix(delete_button)
        connect_weak(row, "activated", self._on_row_activated, entry)
        self._rows[entry] = row
        return row

    def _open(self, start: datetime, end: datetime, entry: Entry | None) -> None:
        page = EntryPage(start, end, adding=entry is None)
        connect_weak(page, "save", self._on_save, entry)
        self.navigation_view.push(page)

    def _reveal(self, entry: Entry) -> bool:
        row = self._rows.get(entry)
        if row is not None:
            self.viewport.scroll_to(row, None)
            row.grab_focus()
        return GLib.SOURCE_REMOVE

    @Gtk.Template.Callback()
    def on_project_changed(self, *_args) -> None:
        if self._ready:
            self._load()

    @Gtk.Template.Callback()
    def on_add_clicked(self, *_args) -> None:
        if self.project_id is None:
            return
        now = local_now()
        day = now.date() if self._since <= now < self._until else self._since.date()
        start = datetime.combine(day, now.time()).astimezone()
        self._open(start, start, None)

    def _on_row_activated(self, _row, entry: Entry) -> None:
        self._open(entry.start, entry.end, entry)

    def _on_save(self, _page, start: datetime, end: datetime, entry: Entry | None) -> None:
        if entry is None:
            saved = self.session.add_entry(self.project_id, start, end)
        else:
            saved = self.session.replace_entry(entry, start, end)
        self._load()
        self.navigation_view.pop()
        # once laid out
        GLib.idle_add(self._reveal, saved)

    def _on_delete_clicked(self, _button, entry: Entry) -> None:
        self.session.remove_entry(entry)
        self._load()
        toast = Adw.Toast(title=_("Times deleted"), button_label=_("_Undo"))
        connect_weak(toast, "button-clicked", self._on_undo, entry)
        self._toast = toasts.replace(self.toast_overlay, self._toast, toast)

    def _on_undo(self, _toast, entry: Entry) -> None:
        self.session.add_entry(entry.project_id, entry.start, entry.end)
        self._load()
