# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Main window: Track, Daily and Weekly views and the timer bar.

Closing it while tracking only hides it.
"""

from datetime import timedelta

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from ..core import timefmt
from ..core.tracker import day_start, local_now
from . import backup_files, dates, toasts
from .history_view import HistoryView  # noqa: F401  (used in window.blp)
from .lifetime import connect_weak
from .project_dialog import ProjectDialog
from .project_row import ProjectRow
from .project_settings import ProjectSettings
from .removal import confirm_removal
from .session import Session
from .timer_bar import TimerBar  # noqa: F401  (used in window.blp)

APP_ID = "io.github.p3732.pocketwatch"


def app_settings() -> Gio.Settings | None:
    """App GSettings, or None if the schema is not installed."""
    source = Gio.SettingsSchemaSource.get_default()
    schema = source.lookup(APP_ID, True) if source is not None else None
    return Gio.Settings.new_full(schema, None, None) if schema is not None else None


@Gtk.Template(resource_path="/io/github/p3732/pocketwatch/ui/window.ui")
class PocketwatchWindow(Adw.ApplicationWindow):
    __gtype_name__ = "PocketwatchWindow"

    toolbar_view = Gtk.Template.Child()
    toast_overlay = Gtk.Template.Child()
    track_stack = Gtk.Template.Child()
    project_list = Gtk.Template.Child()
    timer_bar = Gtk.Template.Child()
    add_button = Gtk.Template.Child()
    view_stack = Gtk.Template.Child()
    day_view = Gtk.Template.Child()
    date_bar = Gtk.Template.Child()
    date_switchers = Gtk.Template.Child()
    week_view = Gtk.Template.Child()

    def __init__(self, session: Session, **kwargs):
        super().__init__(**kwargs)
        self.session = session
        self._toast: Adw.Toast | None = None
        self._rows: dict[str, ProjectRow] = {}
        self._settings = app_settings()
        self._restore_size()

        self._add_action("add-project", lambda *_: ProjectDialog(session).present(self))
        self._add_action("add-times", lambda *_: self._history_view().open_times(adding=True))
        self._add_action("configure-projects", lambda *_: ProjectSettings(session).present(self))
        self._add_action("close", lambda *_: self.close())
        self._add_action(
            "import", lambda *_: backup_files.import_file(self, session, self.show_toast)
        )
        self._add_action(
            "export-csv", lambda *_: backup_files.export_csv(self, session, self.show_toast)
        )
        self._add_action(
            "export-stt", lambda *_: backup_files.export_stt(self, session, self.show_toast)
        )
        self._add_action(
            "edit-project",
            lambda _a, id_: ProjectDialog(session, id_.get_string()).present(self),
            "s",
        )
        self._add_action(
            "remove-project", lambda _a, id_: confirm_removal(self, session, id_.get_string()), "s"
        )
        # after the focused widget: buttons and rows keep Space
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.BUBBLE)
        self.key_controller = keys
        keys.connect("key-pressed", self._on_key_pressed)
        self.add_controller(keys)

        self.day_view.setup(session, weekly=False)
        self.week_view.setup(session, weekly=True)
        self.date_switchers.add_named(self.day_view.switcher, "day")
        self.date_switchers.add_named(self.week_view.switcher, "week")
        self.on_view_changed()
        self._handlers = [
            session.connect("changed", lambda *_: self._sync()),
            session.connect("tick", lambda *_: self._on_tick()),
        ]
        self._midnight_id = 0
        self._schedule_midnight()
        self._sync()

    def _history_view(self):
        return (
            self.day_view if self.view_stack.get_visible_child_name() == "day" else self.week_view
        )

    @Gtk.Template.Callback()
    def on_view_changed(self, *_args) -> None:
        """Track adds projects; Daily and Weekly add times and switch dates."""
        name = self.view_stack.get_visible_child_name()
        tracking = name == "track"
        self.date_bar.set_visible(not tracking)
        # added after the template
        if self.date_switchers.get_child_by_name(name) is not None:
            self.date_switchers.set_visible_child_name(name)
        label = _("Add Project") if tracking else _("Add Times")
        self.add_button.set_action_name("win.add-project" if tracking else "win.add-times")
        self.add_button.set_tooltip_text(label)
        self.add_button.update_property([Gtk.AccessibleProperty.LABEL], [label])

    def release(self) -> None:
        """Before destruction; quitting skips close-request."""
        self._save_size()
        for handler in self._handlers:
            self.session.disconnect(handler)
        if self._midnight_id:
            GLib.source_remove(self._midnight_id)
            self._midnight_id = 0

    def do_close_request(self) -> bool:
        self._save_size()
        if self.session.tracker.running:
            self.get_application().background.request(self, self._on_background_answer)
            return True
        return False

    def _on_background_answer(self, granted: bool) -> None:
        if not self.session.tracker.running:
            self.close()
        elif granted:
            self.set_visible(False)
            self.get_application().notify_background_tracking()
        else:
            self.show_toast(_("Can’t run in the background"))

    def show_toast(self, title: str) -> None:
        self._toast = toasts.replace(self.toast_overlay, self._toast, Adw.Toast(title=title))

    def _on_key_pressed(self, _controller, keyval, _keycode, state) -> bool:
        """Keys no focused widget used, outside dialogs and text fields."""
        if self.get_visible_dialog() is not None or isinstance(self.get_focus(), Gtk.Editable):
            return False
        modifiers = state & Gtk.accelerator_get_default_mod_mask()
        if keyval == Gdk.KEY_space and not modifiers:
            action = "start-stop"
        elif keyval in (Gdk.KEY_x, Gdk.KEY_X) and modifiers == Gdk.ModifierType.CONTROL_MASK:
            action = "stop"
        else:
            return False
        self.get_application().activate_action(action, None)
        return True

    # updates

    def _sync(self) -> None:
        tracker = self.session.tracker
        if [p.id for p in tracker.projects] != list(self._rows):
            self._rebuild()
        today = local_now().date()
        last = tracker.last_intervals()
        for project in tracker.projects:
            row = self._rows[project.id]
            row.update(project)
            row.set_tracked(tracker.is_tracked(project.id))
            row.set_subtitle(dates.last_tracked_text(last.get(project.id), today))
        self.track_stack.set_visible_child_name("projects" if tracker.projects else "empty")
        self.toolbar_view.set_reveal_bottom_bars(bool(tracker.projects))
        self.timer_bar.update(tracker)
        self.day_view.refresh()
        self.week_view.refresh()
        self._update_times()

    def _rebuild(self) -> None:
        """Reuses rows: no replayed animations, focus stays."""
        tracker = self.session.tracker
        rows = {}
        for project in tracker.projects:
            row = self._rows.get(project.id)
            if row is None:
                row = ProjectRow(project)
                row.set_tracked(tracker.is_tracked(project.id), animate=False)
                connect_weak(row, "activated", self._on_row_activated)
            rows[project.id] = row
        for row in self._rows.values():
            if row.project_id not in rows:
                self.project_list.remove(row)
        for index, row in enumerate(rows.values()):
            if row.get_parent() is None:
                self.project_list.insert(row, index)
            elif row.get_index() != index:
                self.project_list.remove(row)
                self.project_list.insert(row, index)
        self._rows = rows

    def _on_row_activated(self, row: ProjectRow) -> None:
        self.session.toggle(row.project_id)

    def _update_times(self) -> None:
        tracker = self.session.tracker
        now = local_now()
        for project_id, row in self._rows.items():
            row.set_time(timefmt.clock(tracker.today(project_id, now)))
        self.timer_bar.update_clock(tracker)

    def _schedule_midnight(self) -> None:
        """Day-relative texts go stale then."""
        now = local_now()
        midnight = day_start(now.date() + timedelta(days=1))
        seconds = int((midnight - now).total_seconds()) + 1
        self._midnight_id = GLib.timeout_add_seconds(seconds, self._on_midnight)

    def _on_midnight(self) -> bool:
        self._sync()
        self._schedule_midnight()
        return GLib.SOURCE_REMOVE

    def _on_tick(self) -> None:
        self._update_times()
        self.day_view.refresh(ticking=True)
        self.week_view.refresh(ticking=True)

    # helpers

    def _add_action(self, name: str, callback, parameter: str | None = None) -> None:
        action = Gio.SimpleAction.new(name, GLib.VariantType(parameter) if parameter else None)
        action.connect("activate", callback)
        self.add_action(action)

    def _restore_size(self) -> None:
        if self._settings is None:
            self.set_default_size(640, 640)
            return
        self.set_default_size(
            self._settings.get_int("window-width"), self._settings.get_int("window-height")
        )
        if self._settings.get_boolean("window-maximized"):
            self.maximize()

    def _save_size(self) -> None:
        if self._settings is None:
            return
        width, height = self.get_default_size()
        self._settings.set_int("window-width", width)
        self._settings.set_int("window-height", height)
        self._settings.set_boolean("window-maximized", self.is_maximized())
