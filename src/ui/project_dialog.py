# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Dialog to add or edit a project."""

from gi.repository import Adw, Gtk

from .project_editor import ProjectEditor  # noqa: F401  (used in project_dialog.blp)
from .session import Session


@Gtk.Template(resource_path="/io/github/p3732/pocketwatch/ui/project_dialog.ui")
class ProjectDialog(Adw.Dialog):
    __gtype_name__ = "PocketwatchProjectDialog"

    editor = Gtk.Template.Child()
    add_button = Gtk.Template.Child()

    def __init__(self, session: Session, project_id: str | None = None):
        super().__init__()
        self.session = session
        self.project_id = project_id
        project = session.tracker.project(project_id) if project_id else None
        if project is None:
            self.editor.setup("", session.tracker.least_used_color())
        else:
            self.set_title(_("Edit Project"))
            self.add_button.set_label(_("_Save"))
            self.editor.setup(project.name, project.color)
            self.add_button.set_sensitive(True)
        self.set_focus(self.editor.name_row)

    @Gtk.Template.Callback()
    def on_editor_changed(self, *_args) -> None:
        self.add_button.set_sensitive(bool(self.editor.name))

    @Gtk.Template.Callback()
    def on_add_clicked(self, *_args) -> None:
        if not self.editor.name:
            return
        if self.project_id is None:
            self.session.add_project(self.editor.name, self.editor.color)
        else:
            self.session.update_project(self.project_id, self.editor.name, self.editor.color)
        self.close()
