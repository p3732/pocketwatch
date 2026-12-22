# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Toasts replacing each other instead of queueing."""

from gi.repository import Adw


def replace(overlay: Adw.ToastOverlay, previous: Adw.Toast | None, toast: Adw.Toast) -> Adw.Toast:
    """Dismisses `previous`; returns `toast`, to pass as `previous` next time."""
    if previous is not None:
        previous.dismiss()
    overlay.add_toast(toast)
    return toast
