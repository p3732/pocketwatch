# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Project name and color, for adding and editing."""

from gi.repository import Adw, GObject, Gtk

from .color_selector import ColorSelector  # noqa: F401  (used in project_editor.blp)

_SIGNAL = (GObject.SignalFlags.RUN_FIRST, None, ())


@Gtk.Template(resource_path="/io/github/p3732/pocketwatch/ui/project_editor.ui")
class ProjectEditor(Adw.PreferencesPage):
    """Signals: `changed`, `name-applied` (editing), `name-activated` (adding),
    `remove-requested`."""

    __gtype_name__ = "PocketwatchProjectEditor"
    __gsignals__ = {  # noqa: RUF012  (read by PyGObject from the class)
        "changed": _SIGNAL,
        "name-applied": _SIGNAL,
        "name-activated": _SIGNAL,
        "remove-requested": _SIGNAL,
    }

    name_row = Gtk.Template.Child()
    color_selector = Gtk.Template.Child()
    remove_group = Gtk.Template.Child()

    def setup(self, name: str, color: str, editing: bool = False) -> None:
        """Editing: names need applying, the project is deletable."""
        self.name_row.set_text(name)
        self.name_row.set_show_apply_button(editing)
        self.color_selector.props.color = color
        self.remove_group.set_visible(editing)

    @property
    def name(self) -> str:
        return self.name_row.get_text().strip()

    @property
    def color(self) -> str:
        return self.color_selector.props.color

    @Gtk.Template.Callback()
    def on_name_changed(self, *_args) -> None:
        self.emit("changed")

    @Gtk.Template.Callback()
    def on_name_applied(self, *_args) -> None:
        self.emit("name-applied")

    @Gtk.Template.Callback()
    def on_name_activated(self, *_args) -> None:
        self.emit("name-activated")

    @Gtk.Template.Callback()
    def on_color_changed(self, *_args) -> None:
        self.emit("changed")

    @Gtk.Template.Callback()
    def on_remove_activated(self, *_args) -> None:
        self.emit("remove-requested")
