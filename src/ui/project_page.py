# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Subpage of the project settings to add or edit a project."""

from gi.repository import Adw, GObject, Gtk

from .project_editor import ProjectEditor  # noqa: F401  (used in project_page.blp)


@Gtk.Template(resource_path="/io/github/p3732/pocketwatch/ui/project_page.ui")
class ProjectPage(Adw.NavigationPage):
    """Signals: `add` (name, color); `rename` (name) on apply or leaving,
    `recolor` (color), `remove-requested`."""

    __gtype_name__ = "PocketwatchProjectPage"
    __gsignals__ = {  # noqa: RUF012  (read by PyGObject from the class)
        "add": (GObject.SignalFlags.RUN_FIRST, None, (str, str)),
        "rename": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
        "recolor": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
        "remove-requested": (GObject.SignalFlags.RUN_FIRST, None, ()),
    }

    add_button = Gtk.Template.Child()
    editor = Gtk.Template.Child()

    def __init__(self, name: str, color: str, adding: bool):
        super().__init__()
        self._adding = adding
        self._name, self._color = name, color
        self.set_title(_("New Project") if adding else name)
        self.add_button.set_visible(adding)
        self.editor.setup(name, color, editing=not adding)

    @Gtk.Template.Callback()
    def on_editor_changed(self, *_args) -> None:
        if self._adding:
            self.add_button.set_sensitive(bool(self.editor.name))
        elif self.editor.color != self._color:
            self._color = self.editor.color
            self.emit("recolor", self._color)

    @Gtk.Template.Callback()
    def on_name_applied(self, *_args) -> None:
        self._apply_name()

    @Gtk.Template.Callback()
    def on_hidden(self, *_args) -> None:
        if not self._adding:
            self._apply_name()

    @Gtk.Template.Callback()
    def on_add(self, *_args) -> None:
        if self._adding and self.editor.name:
            self.emit("add", self.editor.name, self.editor.color)

    @Gtk.Template.Callback()
    def on_remove_requested(self, *_args) -> None:
        self.emit("remove-requested")

    def _apply_name(self) -> None:
        name = self.editor.name
        if name and name != self._name:
            self._name = name
            self.set_title(name)
            self.emit("rename", name)
