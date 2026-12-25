# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Detects the format of a file."""

from . import csv_files, hamster, stt
from .backup import Backup


def read(data: bytes) -> Backup:
    """Raises ValueError if unknown or malformed."""
    if data.startswith(hamster.DATABASE_MAGIC):
        return hamster.read_database(data)
    if data.removeprefix(b"\xef\xbb\xbf").lstrip().startswith(b"<"):
        return hamster.read_xml(data)
    text = data.decode("utf-8-sig")
    first_line = text.partition("\n")[0]
    if first_line.strip() == stt.HEADER:
        return stt.read(text)
    if hamster.is_tsv(first_line):
        return hamster.read_tsv(text)
    return csv_files.read(text)
