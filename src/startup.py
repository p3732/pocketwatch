# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Process setup for the launcher.

Stdlib imports only: `_` exists after `setup_translations`.
"""

import gettext
import locale
import os
import sys
from contextlib import suppress

DOMAIN = "pocketwatch"


def setup_translations(localedir: str) -> None:
    """`_`, `ngettext` and C gettext for GtkBuilder."""
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        # a missing locale mustn't cost the others
        for category in (locale.LC_CTYPE, locale.LC_MESSAGES, locale.LC_TIME, locale.LC_NUMERIC):
            with suppress(locale.Error):
                locale.setlocale(category, "")
    locale.bindtextdomain(DOMAIN, localedir)
    locale.textdomain(DOMAIN)
    gettext.install(DOMAIN, localedir, names=["ngettext"])


def run(version: str, pkgdatadir: str, localedir: str) -> int:
    """Returns the exit status."""
    setup_translations(localedir)

    from gi.repository import Gio

    Gio.Resource.load(os.path.join(pkgdatadir, "pocketwatch.gresource"))._register()

    from .app import PocketwatchApplication

    return PocketwatchApplication(version).run(sys.argv)
