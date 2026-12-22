# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

project(
    'pocketwatch',
    version: '0.1.0',
    meson_version: '>= 1.0.0',
    default_options: [
        'warning_level=2',
        'werror=false',
    ],
)

i18n = import('i18n')
gnome = import('gnome')
python = import('python')

application_id = 'io.github.p3732.pocketwatch'

subdir('data')
subdir('src')
subdir('po')

pytest = find_program('pytest', 'pytest-3', required: false)
if pytest.found()
    test(
        'core',
        pytest,
        args: ['-q', meson.project_source_root() / 'test'],
        workdir: meson.project_source_root(),
        # no __pycache__ in the source tree
        env: {'PYTHONDONTWRITEBYTECODE': '1'},
        suite: 'unit',
    )
endif

# REUSE compliance
reuse = find_program('reuse', required: false)
if reuse.found()
    test(
        'reuse',
        reuse,
        args: ['--root', meson.project_source_root(), 'lint'],
        suite: 'lint',
    )
endif

gnome.post_install(
    glib_compile_schemas: true,
    gtk_update_icon_cache: true,
    update_desktop_database: true,
)
