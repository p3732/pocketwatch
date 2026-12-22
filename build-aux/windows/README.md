# Windows build (MSYS2)

Pocketwatch runs natively on Windows with GTK 4, libadwaita and PyGObject from
[MSYS2](https://www.msys2.org/) (UCRT64 environment). The build installs it
with Meson into a staging prefix, bundles that with PyInstaller and wraps
the bundle in an NSIS installer. CI: `.github/workflows/windows.yml`.

## Build

In an **MSYS2 UCRT64** shell, from the repository root:

```sh
build-aux/windows/install-deps.sh   # pacman packages from packages.txt
python -m pytest -q test            # optional: unit tests
build-aux/windows/build.sh
```

Results in `_windows/`:

| File | What |
|---|---|
| `pocketwatch-<version>-setup.exe` | installer: Program Files, Start Menu, uninstaller |
| `pocketwatch-<version>-portable.zip` | the same bundle to unpack anywhere, `Pocketwatch\pocketwatch.exe` |
| `stage/` | the Meson install; `python stage/share/pocketwatch/pocketwatch-windows.py` runs it unbundled |

## Files

| File | Role |
|---|---|
| `packages.txt` | MSYS2 packages (build, runtime, tests, bundling) |
| `install-deps.sh` | installs them with pacman |
| `build.sh` | Meson → PyInstaller → schemas → checks and start test → zip + installer |
| `pocketwatch.spec` | PyInstaller spec: entry `pocketwatch-windows.py`, data under `share/` like the prefix |
| `installer.nsi` | NSIS script |

## How it differs from Linux

- **Launcher:** `src/pocketwatch-windows.py.in` (installed only on Windows)
  finds its data relative to itself or the bundle (`sys._MEIPASS`), not paths
  fixed at build time. Both launchers call `src/startup.py`.
- **Language:** Windows sets no `LANG`; `startup.py` sets it from the Windows
  display language and binds GTK's libintl (Blueprint texts) with ctypes.
- **Data:** `tracker.json` is in `GLib.get_user_data_dir()`, i.e.
  `%LOCALAPPDATA%\pocketwatch\`.
- **No SIGTERM handler** and **no background portal**: closing the window
  while tracking keeps the process running without asking.
- **GSettings:** `build.sh` compiles GTK's schemas and ours together in the
  bundle (a missing schema aborts the app).

## To check on a real Windows machine

The build has only been written, not run, on Windows. Check in particular:

- GTK's own texts and Pocketwatch's are German with a German display language.
- First weekday and 12/24-hour times: `ui/dates.py` reads them from glibc,
  so on Windows they fall back to Monday and 24 hours.
- Starting Pocketwatch a second time while it runs in the background:
  `GApplication` uniqueness needs a D-Bus session bus, which Windows lacks.
  Without it, each start may become its own instance, with its own copy of
  the tracker state.
- Logging off or shutting down while tracking: without the SIGTERM handler
  the session ends at the last save (at most a minute earlier).
