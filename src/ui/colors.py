# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Project colors: the libadwaita accent colors."""

import math

from gi.repository import Adw, Gdk, GObject, Graphene, Gsk, Gtk


def rgba(color: str) -> Gdk.RGBA:
    """The accent background color, readable with white text."""
    return Adw.AccentColor.to_rgba(getattr(Adw.AccentColor, color.upper()))


def label(color: str) -> str:
    return {
        "blue": _("Blue"),
        "teal": _("Teal"),
        "green": _("Green"),
        "yellow": _("Yellow"),
        "orange": _("Orange"),
        "red": _("Red"),
        "pink": _("Pink"),
        "purple": _("Purple"),
        "slate": _("Slate"),
    }[color]


def circle(cx: float, cy: float, r: float) -> Gsk.RoundedRect:
    # keep the struct: GskRoundedRect isn't boxed, init returns a pointer into it
    rounded = Gsk.RoundedRect()
    rounded.init_from_rect(Graphene.Rect().init(cx - r, cy - r, 2 * r, 2 * r), r)
    return rounded


def append_circle(snapshot: Gtk.Snapshot, cx: float, cy: float, r: float, color: Gdk.RGBA):
    snapshot.push_rounded_clip(circle(cx, cy, r))
    snapshot.append_color(color, Graphene.Rect().init(cx - r, cy - r, 2 * r, 2 * r))
    snapshot.pop()


def farthest_corner(bounds: Graphene.Rect, x: float, y: float) -> float:
    left, top = bounds.get_x(), bounds.get_y()
    right, bottom = left + bounds.get_width(), top + bounds.get_height()
    return max(math.hypot(x - cx, y - cy) for cx in (left, right) for cy in (top, bottom))


class ColorDot(Gtk.Widget):
    __gtype_name__ = "PocketwatchColorDot"

    def __init__(self, **kwargs):
        self._color = "blue"
        self._size = 16
        super().__init__(**kwargs)
        self.set_valign(Gtk.Align.CENTER)

    @GObject.Property(type=str, default="blue")
    def color(self) -> str:
        return self._color

    @color.setter
    def color(self, value: str) -> None:
        self._color = value
        self.queue_draw()

    @GObject.Property(type=int, default=16)
    def size(self) -> int:
        return self._size

    @size.setter
    def size(self, value: int) -> None:
        self._size = value
        self.queue_resize()

    def center(self) -> tuple[float, float]:
        return self.get_width() / 2, self.get_height() / 2

    def do_measure(self, orientation, for_size):
        return self._size, self._size, -1, -1

    def do_snapshot(self, snapshot):
        x, y = self.center()
        append_circle(snapshot, x, y, self._size / 2, rgba(self._color))


class DotRow(Adw.ActionRow):
    """A project with its color dot; `suffixes` precede the icon hinting at activation."""

    def __init__(self, icon_name: str, *suffixes: Gtk.Widget):
        super().__init__(use_markup=False, activatable=True)
        self.dot = ColorDot()
        self.add_prefix(self.dot)
        for widget in suffixes:
            self.add_suffix(widget)
        self.add_suffix(
            Gtk.Image(icon_name=icon_name, accessible_role=Gtk.AccessibleRole.PRESENTATION)
        )

    def show_project(self, project) -> None:
        self.set_title(project.name)
        self.dot.props.color = project.color
