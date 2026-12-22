# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Make src/ importable as the `pocketwatch` package."""

import gettext
import importlib.util
import os
import pathlib
import sys
import time

# the same local day on every machine
os.environ["TZ"] = "UTC"
if hasattr(time, "tzset"):  # not on Windows, where CI runs in UTC
    time.tzset()

SRC = pathlib.Path(__file__).resolve().parent.parent / "src"

# as in the launcher; no catalog: English
gettext.install("pocketwatch", names=["ngettext"])

if "pocketwatch" not in sys.modules:
    spec = importlib.util.spec_from_file_location(
        "pocketwatch", SRC / "__init__.py", submodule_search_locations=[str(SRC)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["pocketwatch"] = module
    spec.loader.exec_module(module)
