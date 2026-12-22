# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Play or stop icon, crossfading between them."""

from gi.repository import GObject, Gtk

FADE_MS = 200


class StateIcon(Gtk.Stack):
    __gtype_name__ = "PocketwatchStateIcon"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # set here: GtkBuilder ignores properties passed to super().__init__
        self.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.set_transition_duration(FADE_MS)
        for name, icon in [
            ("start", "media-playback-start-symbolic"),
            ("stop", "media-playback-stop-symbolic"),
        ]:
            self.add_named(
                Gtk.Image(icon_name=icon, accessible_role=Gtk.AccessibleRole.PRESENTATION), name
            )

    @GObject.Property(type=bool, default=False)
    def tracking(self) -> bool:
        return self.get_visible_child_name() == "stop"

    @tracking.setter
    def tracking(self, value: bool) -> None:
        # unmapped: no fade on first show
        self.set_visible_child_full(
            "stop" if value else "start",
            self.props.transition_type if self.get_mapped() else Gtk.StackTransitionType.NONE,
        )
