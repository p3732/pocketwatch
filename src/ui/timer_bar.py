# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Bottom bar: session time and the start/stop button."""

from gi.repository import GObject, Gtk

from ..core import timefmt
from ..core.tracker import COLORS, Tracker, local_now
from .state_icon import StateIcon  # noqa: F401  (used in timer_bar.blp)


def project_names(projects) -> str:
    # TRANSLATORS: separates project names, as in "Website, Emails"
    return _(", ").join(p.name for p in projects)


@Gtk.Template(resource_path="/io/github/p3732/pocketwatch/ui/timer_bar.ui")
class TimerBar(Gtk.Box):
    __gtype_name__ = "PocketwatchTimerBar"

    clock_label = Gtk.Template.Child()
    status_label = Gtk.Template.Child()
    start_button = Gtk.Template.Child()
    state_icon = Gtk.Template.Child()

    @GObject.Property(type=bool, default=False)
    def compact(self) -> bool:
        """Row-like sizes."""
        return self.has_css_class("compact")

    @compact.setter
    def compact(self, value: bool) -> None:
        if value:
            self.add_css_class("compact")
        else:
            self.remove_css_class("compact")

    def update(self, tracker: Tracker) -> None:
        self.update_clock(tracker)
        projects = tracker.startable_projects()
        names = project_names(projects)
        if tracker.running:
            status = names
        elif names:
            status = _("Last tracked: {projects}").format(projects=names)
        else:
            status = _("Choose a project to start tracking")
        self.status_label.set_label(status)
        self.status_label.set_tooltip_text(status)

        tooltip = _("Stop Tracking") if tracker.running else _("Start Tracking")
        self.state_icon.props.tracking = tracker.running
        self.start_button.set_tooltip_text(tooltip)
        self.start_button.update_property([Gtk.AccessibleProperty.LABEL], [tooltip])
        # the first (last) tracked project's color, else the accent
        color = projects[0].color if projects else None
        for widget, style, on in [
            (self.clock_label, "dimmed", not tracker.running),
            (self.start_button, "suggested-action", color is None),
            (self.start_button, "project-color", color is not None),
            *((self.start_button, c, c == color) for c in COLORS),
        ]:
            if on:
                widget.add_css_class(style)
            else:
                widget.remove_css_class(style)

    def update_clock(self, tracker: Tracker) -> None:
        self.clock_label.set_label(timefmt.clock(tracker.session_time(local_now())))
