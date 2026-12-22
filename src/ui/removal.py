# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

from collections.abc import Callable

from gi.repository import Adw, Gtk

from .session import Session


def confirm_removal(
    parent: Gtk.Widget, session: Session, project_id: str, removed: Callable[[], None] | None = None
) -> None:
    """Removes the project if confirmed, then calls `removed`."""
    project = session.tracker.project(project_id)
    if project is None:
        return
    dialog = Adw.AlertDialog(
        heading=_("Remove Project?"),
        body=_("“{name}” and its tracked time will be removed").format(name=project.name),
    )
    dialog.add_response("cancel", _("_Cancel"))
    dialog.add_response("remove", _("_Remove"))
    dialog.set_response_appearance("remove", Adw.ResponseAppearance.DESTRUCTIVE)
    dialog.set_default_response("cancel")
    dialog.set_close_response("cancel")

    def on_response(_dialog, response: str) -> None:
        if response == "remove":
            session.remove_project(project_id)
            if removed is not None:
                removed()

    dialog.connect("response", on_response)
    dialog.present(parent)
