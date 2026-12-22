# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""A project in the main list, filled with its color while tracked.

The color grows from the dot; content within it turns white.
"""

import weakref

from gi.repository import Adw, Gdk, Gio, GLib, Graphene, Gsk, Gtk

from ..core.tracker import Project
from . import colors
from .colors import ColorDot  # noqa: F401  (used in project_row.blp)
from .state_icon import StateIcon  # noqa: F401  (used in project_row.blp)

ANIMATION_MS = 450
_HOVER = Gdk.RGBA(1, 1, 1, 0.08)
_ACTIVE = Gdk.RGBA(1, 1, 1, 0.16)
_MASK = Gdk.RGBA(0, 0, 0, 1)


def _white_matrix() -> tuple[Graphene.Matrix, Graphene.Vec4]:
    """Turns colors white; alpha × 1.25 makes the 80 % foreground opaque."""
    matrix = Graphene.Matrix()
    matrix.init_from_float([0] * 15 + [1.25])
    offset = Graphene.Vec4()
    offset.init(1, 1, 1, 0)
    return matrix, offset


@Gtk.Template(resource_path="/io/github/p3732/pocketwatch/ui/project_row.ui")
class ProjectRow(Adw.ActionRow):
    __gtype_name__ = "PocketwatchProjectRow"

    dot = Gtk.Template.Child()
    time_label = Gtk.Template.Child()
    state_icon = Gtk.Template.Child()
    menu_button = Gtk.Template.Child()

    def __init__(self, project: Project):
        super().__init__()
        self.project_id = project.id
        self._color = colors.rgba(project.color)
        self._white = _white_matrix()
        self._tracked = False
        self._progress = 0.0
        ref = weakref.ref(self)
        target = Adw.CallbackAnimationTarget.new(
            lambda value: (row := ref()) and row._animate(value)
        )
        self._animation = Adw.TimedAnimation.new(self, 0, 1, ANIMATION_MS, target)
        self._animation.set_easing(Adw.Easing.EASE_IN_OUT_CUBIC)
        menu = Gio.Menu()
        for label, action in [
            (_("_Edit…"), "win.edit-project"),
            (_("_Remove…"), "win.remove-project"),
        ]:
            item = Gio.MenuItem.new(label, None)
            item.set_action_and_target_value(action, GLib.Variant.new_string(project.id))
            menu.append_item(item)
        self.menu_button.set_menu_model(menu)
        self.update(project)

    def update(self, project: Project) -> None:
        self.set_title(project.name)
        self.dot.props.color = project.color
        self._color = colors.rgba(project.color)
        self.queue_draw()

    def set_time(self, text: str) -> None:
        self.time_label.set_label(text)

    def set_tracked(self, tracked: bool, animate: bool = True) -> None:
        if tracked == self._tracked:
            return
        self._tracked = tracked
        self.state_icon.props.tracking = tracked
        if tracked:
            self.time_label.remove_css_class("dimmed")
        else:
            self.time_label.add_css_class("dimmed")
        self.update_property(
            [Gtk.AccessibleProperty.DESCRIPTION], [_("Tracking") if tracked else ""]
        )
        self._animation.pause()
        if animate and self.get_mapped():
            self._animation.set_value_from(self._progress)
            self._animation.set_value_to(1 if tracked else 0)
            self._animation.play()
        else:
            self._animate(1 if tracked else 0)

    def _animate(self, value: float) -> None:
        self._progress = value
        # the fill starts as the dot
        self.dot.set_opacity(0 if value > 0 else 1)
        # focus ring outside the color
        if value >= 0.5:
            self.add_css_class("tracking")
        else:
            self.remove_css_class("tracking")
        self.queue_draw()

    def do_snapshot(self, snapshot):
        if self._progress <= 0:
            self._snapshot_children(snapshot)
            return
        # border box; (0, 0) is the content box corner
        _, bounds = self.compute_bounds(self)
        filled = self._progress >= 1
        if not filled:
            x, y, radius = self._fill_circle(bounds)
            # outside the circle: content as usual
            snapshot.push_mask(Gsk.MaskMode.INVERTED_ALPHA)
            colors.append_circle(snapshot, x, y, radius, _MASK)
            snapshot.pop()
            self._snapshot_children(snapshot)
            snapshot.pop()
            # inside: color and white content; `overflow: hidden` rounds the edges
            snapshot.push_rounded_clip(colors.circle(x, y, radius))
        snapshot.append_color(self._color, bounds)
        if filled:
            flags = self.get_state_flags()
            if flags & Gtk.StateFlags.ACTIVE:
                snapshot.append_color(_ACTIVE, bounds)
            elif flags & Gtk.StateFlags.PRELIGHT:
                snapshot.append_color(_HOVER, bounds)
        snapshot.push_color_matrix(*self._white)
        self._snapshot_children(snapshot)
        snapshot.pop()
        if not filled:
            snapshot.pop()

    def _fill_circle(self, bounds: Graphene.Rect) -> tuple[float, float, float]:
        """Grows from the dot to the farthest corner."""
        _, center = self.dot.compute_point(self, Graphene.Point().init(*self.dot.center()))
        start = self.dot.props.size / 2
        reach = colors.farthest_corner(bounds, center.x, center.y)
        return center.x, center.y, start + (reach - start) * self._progress

    def _snapshot_children(self, snapshot) -> None:
        child = self.get_first_child()
        while child is not None:
            self.snapshot_child(child, snapshot)
            child = child.get_next_sibling()
