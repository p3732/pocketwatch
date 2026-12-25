# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

import sqlite3

import pytest
from pocketwatch.core import formats

STT = "app simple time tracker\nrecordType\t1\tWeb\t\t9\t0\nrecord\t1\t1\t0\t1000\t\t\n"
CSV = "project,start,end\nWeb,2026-12-21 09:00,2026-12-21 10:00\n"
TSV = "a\tb\tc\td\te\tf\tg\nWeb\t2026-12-21 09:00\t2026-12-21 10:00\t60\t\t\t\n"
XML = (
    '<activities><activity name="Web" start_time="2026-12-21 09:00"'
    ' end_time="2026-12-21 10:00"/></activities>'
)


def database() -> bytes:
    connection = sqlite3.connect(":memory:")
    connection.executescript("""
        CREATE TABLE categories(id, name);
        CREATE TABLE activities(id, name, category_id);
        CREATE TABLE facts(activity_id, start_time, end_time);
        INSERT INTO activities VALUES (1, 'Web', -1);
        INSERT INTO facts VALUES (1, '2026-12-21 09:00:00', '2026-12-21 10:00:00');
    """)
    data = connection.serialize()
    connection.close()
    return data


@pytest.mark.parametrize(
    "data",
    [STT.encode(), CSV.encode(), CSV.encode("utf-8-sig"), TSV.encode(), XML.encode(), database()],
    ids=["simple-time-tracker", "csv", "csv-bom", "hamster-tsv", "hamster-xml", "hamster-db"],
)
def test_detection(data):
    (record,) = formats.read(data).records
    assert record.project == "Web"


@pytest.mark.parametrize("data", [b"", b"text", b"\xff\xfe\x00", b"<html/>"])
def test_unknown_formats(data):
    with pytest.raises(ValueError):
        formats.read(data)
