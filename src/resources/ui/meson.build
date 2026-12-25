# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

# Every .ui is listed as an output to only recompile the outdated ones.

ui_blueprint_names = [
    'color_selector',
    'entry_page',
    'history_view',
    'import_dialog',
    'project_dialog',
    'project_editor',
    'project_page',
    'project_row',
    'project_settings',
    'shortcuts-dialog',
    'timer_bar',
    'times_dialog',
    'window',
]

blueprint_files = []
ui_files = []
foreach name : ui_blueprint_names
    blueprint_files += name + '.blp'
    ui_files += name + '.ui'
endforeach

ui_blueprints = custom_target(
    'ui-blueprints',
    input: files(blueprint_files),
    output: ui_files,
    command: [
        blueprint_cmd,
        'batch-compile',
        '@OUTDIR@',
        '@CURRENT_SOURCE_DIR@',
        '@INPUT@',
    ],
)
