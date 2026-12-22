# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Process setup shared by the launchers.

Stdlib imports only: `_` exists after `setup_translations`.
"""

import gettext
import locale
import os
import sys
from contextlib import suppress

DOMAIN = "pocketwatch"
_LANGUAGE_VARIABLES = ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG")

_LOCALE_CATEGORIES = [locale.LC_CTYPE, locale.LC_TIME, locale.LC_NUMERIC]
if hasattr(locale, "LC_MESSAGES"):  # not on Windows
    _LOCALE_CATEGORIES.append(locale.LC_MESSAGES)


def _set_lang_from_display_language() -> None:
    """Windows sets none of the gettext language variables."""
    if any(os.environ.get(name) for name in _LANGUAGE_VARIABLES):
        return
    import ctypes

    name = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage())
    if name:
        os.environ["LANG"] = name


def _bind_libintl(localedir: str) -> None:
    """For Blueprint templates; locale.bindtextdomain is Unix-only.
    Call after loading GLib to get GTK's libintl."""
    import ctypes

    for dll in ("libintl-8.dll", "intl.dll"):
        try:
            intl = ctypes.CDLL(dll)
            break
        except OSError:
            continue
    else:
        return

    def function(name: str):
        return getattr(intl, "libintl_" + name, None) or getattr(intl, name, None)

    wbind, bind = function("wbindtextdomain"), function("bindtextdomain")
    codeset, textdomain = function("bind_textdomain_codeset"), function("textdomain")
    if (wbind is None and bind is None) or codeset is None or textdomain is None:
        return
    domain = DOMAIN.encode()
    if wbind is not None:  # gettext ≥ 0.21
        wbind.argtypes = (ctypes.c_char_p, ctypes.c_wchar_p)
        wbind.restype = ctypes.c_void_p
        wbind(domain, localedir)
    else:
        bind.argtypes = (ctypes.c_char_p, ctypes.c_char_p)
        bind.restype = ctypes.c_char_p
        bind(domain, localedir.encode("mbcs"))
    for func in (codeset, textdomain):
        func.restype = ctypes.c_char_p
    codeset(domain, b"UTF-8")
    textdomain(domain)


def setup_translations(localedir: str) -> None:
    """`_`, `ngettext` and C gettext for GtkBuilder."""
    if sys.platform == "win32":
        _set_lang_from_display_language()
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        # a missing locale mustn't cost the others
        for category in _LOCALE_CATEGORIES:
            with suppress(locale.Error):
                locale.setlocale(category, "")
    if sys.platform == "win32":
        from gi.repository import GLib  # noqa: F401  loads libintl-8.dll

        _bind_libintl(localedir)
    else:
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
