# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Adding, renaming, recoloring and removing projects."""

from gi.repository import Adw, Gtk

from ..core.tracker import Project
from .colors import DotRow
from .lifetime import connect_weak, weak_callback
from .project_page import ProjectPage
from .removal import confirm_removal
from .session import Session


@Gtk.Template(resource_path="/io/github/p3732/pocketwatch/ui/project_settings.ui")
class ProjectSettings(Adw.PreferencesDialog):
    __gtype_name__ = "PocketwatchProjectSettings"

    stack = Gtk.Template.Child()
    project_list = Gtk.Template.Child()

    def __init__(self, session: Session):
        super().__init__()
        self.session = session
        self._rows: dict[str, DotRow] = {}
        self._add_row = Adw.ButtonRow(
            title=_("_Add Project…"), use_underline=True, start_icon_name="list-add-symbolic"
        )
        connect_weak(self._add_row, "activated", self._on_add_activated)
        self._handler = connect_weak(session, "changed", self._on_session_changed)
        self.connect("closed", lambda *_: session.disconnect(self._handler))
        self._on_session_changed(session)

    def _on_session_changed(self, session: Session) -> None:
        projects = session.tracker.projects
        self.stack.set_visible_child_name("list" if projects else "empty")
        if [p.id for p in projects] != list(self._rows):
            # reuse rows, keeping focus
            rows = {p.id: self._rows.pop(p.id, None) or self._project_row(p) for p in projects}
            for row in [*self._rows.values(), *rows.values(), self._add_row]:
                if row.get_parent() is not None:
                    self.project_list.remove(row)
            self._rows = rows
            for row in [*rows.values(), self._add_row]:
                self.project_list.append(row)
        for project in projects:
            self._rows[project.id].show_project(project)

    def _project_row(self, project: Project) -> DotRow:
        row = DotRow("go-next-symbolic")
        connect_weak(row, "activated", self._on_row_activated, project.id)
        return row

    def _on_row_activated(self, _row, project_id: str) -> None:
        project = self.session.tracker.project(project_id)
        if project is None:
            return
        page = ProjectPage(project.name, project.color, adding=False)
        connect_weak(page, "rename", self._on_rename, project_id)
        connect_weak(page, "recolor", self._on_recolor, project_id)
        connect_weak(page, "remove-requested", self._on_remove_requested, project_id)
        self.push_subpage(page)

    @Gtk.Template.Callback()
    def on_add_clicked(self, *_args) -> None:
        self._on_add_activated(None)

    def _on_add_activated(self, _row) -> None:
        page = ProjectPage("", self.session.tracker.least_used_color(), adding=True)
        connect_weak(page, "add", self._on_add)
        self.push_subpage(page)

    def _on_add(self, _page, name: str, color: str) -> None:
        self.session.add_project(name, color)
        self.pop_subpage()

    def _on_rename(self, _page, name: str, project_id: str) -> None:
        self.session.update_project(project_id, name=name)

    def _on_recolor(self, _page, color: str, project_id: str) -> None:
        self.session.update_project(project_id, color=color)

    def _on_remove_requested(self, _page, project_id: str) -> None:
        confirm_removal(self, self.session, project_id, weak_callback(self.pop_subpage))
