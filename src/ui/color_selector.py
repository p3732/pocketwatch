# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""A row of round buttons, one per accent color."""

from gi.repository import Adw, GObject, Gtk

from ..core.tracker import COLORS
from . import colors
from .lifetime import connect_weak


@Gtk.Template(resource_path="/io/github/p3732/pocketwatch/ui/color_selector.ui")
class ColorSelector(Adw.PreferencesRow):
    __gtype_name__ = "PocketwatchColorSelector"

    box = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._color = COLORS[0]
        self._buttons: dict[str, Gtk.ToggleButton] = {}
        for color in COLORS:
            button = Gtk.ToggleButton(
                child=Gtk.Image(icon_name="object-select-symbolic"),
                tooltip_text=colors.label(color),
                css_classes=["color-button", "project-color", color],
            )
            button.update_property([Gtk.AccessibleProperty.LABEL], [colors.label(color)])
            if self._buttons:
                button.set_group(self._buttons[COLORS[0]])
            connect_weak(button, "toggled", self._on_toggled, color)
            self._buttons[color] = button
            self.box.append(button)
        self._buttons[self._color].set_active(True)

    @GObject.Property(type=str, default=COLORS[0])
    def color(self) -> str:
        return self._color

    @color.setter
    def color(self, value: str) -> None:
        if value in self._buttons:
            self._buttons[value].set_active(True)

    def _on_toggled(self, button: Gtk.ToggleButton, color: str) -> None:
        if button.get_active() and color != self._color:
            self._color = color
            self.notify("color")
