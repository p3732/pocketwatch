#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

set -uo pipefail
cd "$(dirname "$0")/.."

status=0
find src -name '*.blp' -exec blueprint-compiler format --fix {} + || status=1
meson format --inplace --recursive || status=1
if command -v ruff >/dev/null; then
    ruff check --fix --select I --config build-aux/ruff.toml src test || status=1
    ruff format --config build-aux/ruff.toml src test || status=1
else
    echo "ruff not found, install it with e.g. 'pip install --user ruff'" >&2
    status=1
fi
exit $status
