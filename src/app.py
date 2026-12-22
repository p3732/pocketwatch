# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

import signal
import sys

import gi

gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
gi.require_version("Gsk", "4.0")
gi.require_version("Gtk", "4.0")

from gi.repository import Adw, Gio, GLib, Gtk

from .core.tracker import local_now
from .ui.background import BackgroundStatus
from .ui.session import Session
from .ui.timer_bar import project_names
from .ui.window import APP_ID, PocketwatchWindow

NOTIFICATION_ID = "background"


class PocketwatchApplication(Adw.Application):
    """Keeps running for a session while its window is hidden."""

    def __init__(self, version: str):
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
            resource_base_path="/io/github/p3732/pocketwatch",
        )
        self.version = version
        self.session: Session | None = None
        self.background: BackgroundStatus | None = None
        self.create_action("quit", lambda *_: self.stop_and_quit(), ["<primary>q"])
        self.create_action("about", self.on_about_action)
        self.create_action("show-window", lambda *_: self.activate())
        self.create_action("start-stop", lambda *_: self.session.start_or_stop())
        self.create_action("stop", lambda *_: self.session.stop())
        self.set_accels_for_action("win.add-project", ["<primary>n"])
        self.set_accels_for_action("win.configure-projects", ["<primary>comma"])
        self.set_accels_for_action("win.close", ["<primary>w"])

    def do_startup(self):
        Adw.Application.do_startup(self)
        self.session = Session()
        self.session.connect("changed", lambda *_: self._on_session_changed())
        self.background = BackgroundStatus()
        if sys.platform != "win32":
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, self._on_sigterm)
        self._on_session_changed()

    def do_activate(self):
        window = self.props.active_window or next(iter(self.get_windows()), None)
        if window is None:
            window = PocketwatchWindow(self.session, application=self)
        window.present()
        self.withdraw_notification(NOTIFICATION_ID)

    def do_window_removed(self, window):
        if isinstance(window, PocketwatchWindow):
            window.release()
        Adw.Application.do_window_removed(self, window)

    def do_shutdown(self):
        if self.session is not None:
            self.session.save()
        Adw.Application.do_shutdown(self)

    def notify_background_tracking(self) -> None:
        notification = Gio.Notification.new(_("Still Tracking Time"))
        notification.set_body(
            _("Pocketwatch keeps tracking {projects}").format(
                projects=project_names(self.session.tracker.tracked_projects())
            )
        )
        notification.set_default_action("app.show-window")
        notification.add_button(_("Stop"), "app.stop")
        self.send_notification(NOTIFICATION_ID, notification)

    def stop_and_quit(self) -> None:
        self.session.stop()
        self.withdraw_notification(NOTIFICATION_ID)
        # hidden windows would keep the app alive
        for window in list(self.get_windows()):
            window.destroy()
        self.quit()

    def _on_session_changed(self) -> None:
        tracker = self.session.tracker
        self.lookup_action("start-stop").set_enabled(
            tracker.running or bool(tracker.startable_projects())
        )
        self.lookup_action("stop").set_enabled(tracker.running)
        if tracker.running:
            names = project_names(tracker.tracked_projects())
            self.background.set_message(_("Tracking {projects}").format(projects=names))
        else:
            self.withdraw_notification(NOTIFICATION_ID)
            # a hidden window has nothing left to track
            for window in list(self.get_windows()):
                if isinstance(window, PocketwatchWindow) and not window.get_visible():
                    window.destroy()

    def _on_sigterm(self) -> bool:
        # startable again next time
        self.session.tracker.stop(local_now())
        self.session.save()
        self.quit()
        return GLib.SOURCE_REMOVE

    def on_about_action(self, *_args):
        about = Adw.AboutDialog(
            application_name=_("Pocketwatch"),
            application_icon=APP_ID,
            developer_name=_("The Pocketwatch Developers"),
            version=self.version,
            license_type=Gtk.License.GPL_3_0,
            comments=_("Track time spent on projects"),
            website="https://github.com/p3732/pocketwatch/",
            issue_url="https://github.com/p3732/pocketwatch/issues",
        )
        about.present(self.props.active_window)

    def create_action(self, name, callback, shortcuts=None):
        action = Gio.SimpleAction.new(name, None)
        action.connect("activate", callback)
        self.add_action(action)
        if shortcuts:
            self.set_accels_for_action(f"app.{name}", shortcuts)
