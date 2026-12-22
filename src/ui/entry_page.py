# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Subpage editing the date, start and end of one time entry."""

from datetime import datetime, timedelta

from gi.repository import Adw, GObject, Gtk

from . import dates


@Gtk.Template(resource_path="/io/github/p3732/pocketwatch/ui/entry_page.ui")
class EntryPage(Adw.NavigationPage):
    """Signals: `save` with a valid start and end."""

    __gtype_name__ = "PocketwatchEntryPage"
    __gsignals__ = {  # noqa: RUF012  (read by PyGObject from the class)
        "save": (GObject.SignalFlags.RUN_FIRST, None, (object, object)),
    }

    date_row = Gtk.Template.Child()
    date_button = Gtk.Template.Child()
    calendar = Gtk.Template.Child()
    start_field = Gtk.Template.Child()
    end_field = Gtk.Template.Child()
    save_button = Gtk.Template.Child()

    def __init__(self, start: datetime, end: datetime, adding: bool):
        super().__init__()
        self.set_title(_("Add Times") if adding else _("Edit Times"))
        self.save_button.set_label(_("_Add") if adding else _("_Save"))
        start, end = start.astimezone(), end.astimezone()
        self._day = start.date()
        # an entry may end on a later day
        self._end_days = (end.date() - start.date()).days
        self._setting_date = False
        self.start_field.set_text(dates.time_text(start))
        self.end_field.set_text(dates.time_text(end))
        self._show_day()

    def _show_day(self) -> None:
        self.date_row.set_subtitle(dates.day_text(self._day, "%A, %-e %B %Y"))
        self._setting_date = True
        self.calendar.set_date(dates.to_glib(self._day))
        self._setting_date = False

    @Gtk.Template.Callback()
    def on_shown(self, *_args) -> None:
        self.start_field.grab_focus()

    @Gtk.Template.Callback()
    def on_day_selected(self, *_args) -> None:
        if self._setting_date:
            return
        self._day = dates.from_glib(self.calendar.get_date())
        self.date_button.popdown()
        self._show_day()

    @Gtk.Template.Callback()
    def on_changed(self, field: Adw.EntryRow) -> None:
        field.remove_css_class("error")

    @Gtk.Template.Callback()
    def on_save(self, *_args) -> None:
        start = dates.parse_time(self.start_field.get_text(), self._day)
        end_day = self._day + timedelta(days=self._end_days)
        end = dates.parse_time(self.end_field.get_text(), end_day)
        for field, time in [(self.start_field, start), (self.end_field, end)]:
            if time is None:
                field.add_css_class("error")
        if start is None or end is None:
            return
        if not start < end:
            self.end_field.add_css_class("error")
            return
        self.emit("save", start, end)
