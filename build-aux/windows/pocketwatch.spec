# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

# Bundles the Meson install in POCKETWATCH_STAGE; sys._MEIPASS mirrors its share/.

import os
import sys
from pathlib import Path

stage = Path(os.environ["POCKETWATCH_STAGE"])
icon = os.environ.get("POCKETWATCH_ICON")
root = Path(SPECPATH).parents[1]  # noqa: F821  (set by PyInstaller)
share = stage / "share"
pkgdatadir = share / "pocketwatch"
package = pkgdatadir / "pocketwatch"

# some modules are imported lazily
modules = (path.relative_to(package).with_suffix("").parts for path in package.rglob("*.py"))
hiddenimports = sorted(
    ".".join(("pocketwatch", *parts)).removesuffix(".__init__") for parts in modules
)
hiddenimports += [f"gi.repository.{ns}" for ns in ("Adw", "Gsk", "Graphene", "PangoCairo")]
# time zone data for zoneinfo
hiddenimports.append("tzdata")

datas = [
    (str(pkgdatadir / "pocketwatch.gresource"), "share/pocketwatch"),
    (str(share / "icons" / "hicolor"), "share/icons/hicolor"),
]
for catalog in (share / "locale").glob("*/LC_MESSAGES/pocketwatch.mo"):
    datas.append((str(catalog), catalog.parent.relative_to(stage).as_posix()))

languages = [
    line.strip()
    for line in (root / "po" / "LINGUAS").read_text().splitlines()
    if line.strip() and not line.startswith("#")
]

sys.path.insert(0, str(pkgdatadir))

a = Analysis(  # noqa: F821
    [str(pkgdatadir / "pocketwatch-windows.py")],
    pathex=[str(pkgdatadir)],
    datas=datas,
    hiddenimports=hiddenimports,
    hooksconfig={
        "gi": {
            "module-versions": {"Gtk": "4.0", "Gdk": "4.0", "Gsk": "4.0"},
            "icons": ["Adwaita", "hicolor"],
            "themes": [],
            "languages": ["en_GB", *languages],
        },
    },
    excludes=["tkinter", "pytest"],
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    exclude_binaries=True,
    name="pocketwatch",
    console=False,
    icon=icon,
)
coll = COLLECT(exe, a.binaries, a.datas, name="pocketwatch")  # noqa: F821
