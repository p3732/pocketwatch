# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Signal handlers that don't keep their owner alive.

A child's signal connected to a widget's method forms a cycle the GC can't see
(child -> closure -> widget -> child). Template callbacks and the widget's own
signals don't.
"""

from gi.repository import GObject


def weak_callback(method):
    """Calls bound `method` while its GObject exists."""
    owner: GObject.Object = method.__self__
    ref, func = owner.weak_ref(), method.__func__

    def call(*args):
        obj = ref()
        return func(obj, *args) if obj is not None else None

    return call


def connect_weak(obj: GObject.Object, signal: str, method, *extra) -> int:
    return obj.connect(signal, weak_callback(method), *extra)
