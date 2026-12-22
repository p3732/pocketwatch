# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

# GResource bundle: Blueprints (ui/) and the style sheet.

subdir('ui')

gnome.compile_resources(
    'pocketwatch',
    'pocketwatch.gresources.xml',
    source_dir: [
        meson.current_source_dir(),
        meson.current_source_dir() / 'icons' / 'scalable' / 'actions',
        # the compiled ui/*.ui files
        meson.current_build_dir(),
    ],
    gresource_bundle: true,
    install: true,
    install_dir: pkgdatadir,
    dependencies: ui_blueprints,
)
