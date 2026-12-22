# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Background portal: permission and status text; no-op outside a sandbox."""

from collections.abc import Callable

import gi
from gi.repository import Gio, GLib, Gtk

try:
    gi.require_version("Xdp", "1.0")
    from gi.repository import Xdp
except ImportError, ValueError:
    Xdp = None

try:
    gi.require_version("XdpGtk4", "1.0")
    from gi.repository import XdpGtk4
except ImportError, ValueError:
    XdpGtk4 = None


class BackgroundStatus:
    def __init__(self):
        self._portal = None
        if Xdp is not None and Xdp.Portal.running_under_sandbox():
            try:
                self._portal = Xdp.Portal.initable_new()
            except Exception as error:  # noqa: BLE001  portal is optional
                print(f"Pocketwatch: no background portal: {error}")

    def request(self, window: Gtk.Window, callback: Callable[[bool], None]) -> None:
        """`callback(granted)`; the system asks once. Granted without a portal."""
        if self._portal is None:
            callback(True)
            return

        def done(portal, result):
            try:
                granted = portal.request_background_finish(result)
            except GLib.Error as error:
                # dismissed means no; a failing portal mustn't stop tracking
                granted = not error.matches(Gio.io_error_quark(), Gio.IOErrorEnum.CANCELLED)
                print(f"Pocketwatch: background request: {error.message}")
            callback(granted)

        parent = XdpGtk4.parent_new_gtk(window) if XdpGtk4 is not None else None
        self._portal.request_background(
            parent,
            _("Pocketwatch keeps tracking time while its window is closed"),
            None,
            Xdp.BackgroundFlags(0),
            None,
            done,
        )

    def set_message(self, message: str) -> None:
        if self._portal is None:
            return
        # portal limit
        if len(message) > 96:
            message = message[:95] + "…"
        self._portal.set_background_status(message, None, self._on_done)

    def _on_done(self, portal, result) -> None:
        try:
            portal.set_background_status_finish(result)
        except Exception as error:  # noqa: BLE001  status is cosmetic
            print(f"Pocketwatch: cannot set background status: {error}")
