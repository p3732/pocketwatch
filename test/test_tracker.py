# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

import time
from datetime import UTC, datetime, timedelta

import pytest
from pocketwatch.core import storage, timefmt
from pocketwatch.core.tracker import COLORS, Tracker

T0 = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)


def at(minutes: float) -> datetime:
    return T0 + timedelta(minutes=minutes)


@pytest.fixture
def tracker() -> Tracker:
    tracker = Tracker()
    tracker.add_project("Website", "blue")
    tracker.add_project("Emails", "green")
    return tracker


def ids(tracker: Tracker) -> tuple[str, str]:
    return tracker.projects[0].id, tracker.projects[1].id


def test_start_begins_running_session(tracker):
    web, _ = ids(tracker)
    tracker.start(web, at(0))
    assert tracker.running
    assert tracker.today(web, at(10)) == timedelta(minutes=10)
    assert tracker.session_time(at(10)) == timedelta(minutes=10)


def test_several_projects_at_once(tracker):
    web, mail = ids(tracker)
    tracker.start(web, at(0))
    tracker.start(mail, at(5))
    assert tracker.today(web, at(10)) == timedelta(minutes=10)
    assert tracker.today(mail, at(10)) == timedelta(minutes=5)
    # the session clock counts wall time, not the sum of projects
    assert tracker.session_time(at(10)) == timedelta(minutes=10)


def test_stop_ends_session_and_remembers_projects(tracker):
    web, mail = ids(tracker)
    tracker.start(web, at(0))
    tracker.start(mail, at(0))
    tracker.stop(at(10))
    assert not tracker.running
    assert tracker.session_time(at(20)) == timedelta()
    assert tracker.today(web, at(20)) == timedelta(minutes=10)
    assert {p.id for p in tracker.startable_projects()} == {web, mail}
    # starting without a session tracks the last projects again
    tracker.start_last(at(30))
    assert tracker.running and set(tracker.tracked) == {web, mail}
    assert tracker.session_time(at(31)) == timedelta(minutes=1)


def test_finishing_last_project_ends_session(tracker):
    web, _ = ids(tracker)
    tracker.toggle(web, at(0))
    tracker.toggle(web, at(3))
    assert not tracker.running
    assert tracker.today(web, at(5)) == timedelta(minutes=3)
    assert [p.id for p in tracker.startable_projects()] == [web]


def test_today_starts_at_midnight(tracker):
    web, _ = ids(tracker)
    late = datetime(2026, 12, 20, 23, 0, tzinfo=UTC)
    tracker.start(web, late)
    tracker.stop(late + timedelta(hours=2))
    assert tracker.today(web, late + timedelta(hours=3)) == timedelta(hours=1)


@pytest.fixture
def central_europe(monkeypatch):
    if not hasattr(time, "tzset"):
        pytest.skip("needs time.tzset (not on Windows)")
    # summer time from the last Sunday of March, 02:00, as a POSIX rule (needs no tzdata)
    monkeypatch.setenv("TZ", "CET-1CEST,M3.5.0,M10.5.0/3")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_today_starts_at_local_midnight_on_dst_change(tracker, central_europe):
    web, _ = ids(tracker)
    # 29 March 2026 starts at 00:00 CET (23:00 UTC), but noon has CEST (+02:00)
    tracker.start(web, datetime(2026, 3, 28, 22, 30, tzinfo=UTC))
    tracker.stop(datetime(2026, 3, 28, 23, 30, tzinfo=UTC))
    noon = datetime(2026, 3, 29, 12, 0).astimezone()
    assert noon.utcoffset() == timedelta(hours=2)
    assert tracker.today(web, noon) == timedelta(minutes=30)


def test_intervals_clip_merge_and_include_running(tracker):
    web, mail = ids(tracker)
    tracker.start(web, at(0))
    tracker.stop(at(10))
    tracker.start(web, at(10))  # touching: merged
    tracker.stop(at(20))
    tracker.start(web, at(30))
    tracker.start(mail, at(40))
    spans = tracker.intervals(at(5), at(100), at(50))
    assert spans[web] == [(at(5), at(20)), (at(30), at(50))]
    assert spans[mail] == [(at(40), at(50))]
    assert tracker.intervals(at(60), at(100), at(50)) == {}


def test_last_interval(tracker):
    web, _ = ids(tracker)
    assert web not in tracker.last_intervals()
    tracker.start(web, at(0))
    assert tracker.last_intervals()[web] == (at(0), None)
    tracker.stop(at(10))
    tracker.add_entry(web, at(-30), at(-20))  # earlier, added later
    assert tracker.last_intervals() == {web: (at(0), at(10))}


def test_edit_entries(tracker):
    web, _ = ids(tracker)
    tracker.start(web, at(0))
    tracker.stop(at(60))
    [entry] = tracker.entries_between(at(30), at(90), web)
    assert tracker.entries_between(at(60), at(90), web) == []
    new = tracker.replace_entry(entry, at(10), at(40))
    assert tracker.entries == [new]
    assert tracker.today(web, at(100)) == timedelta(minutes=30)
    with pytest.raises(ValueError):
        tracker.replace_entry(new, at(40), at(40))
    added = tracker.add_entry(web, at(50), at(55))
    assert tracker.entries == [new, added]
    with pytest.raises(ValueError):
        tracker.add_entry(web, at(55), at(50))
    tracker.remove_entry(new)
    assert tracker.entries == [added]
    assert tracker.today(web, at(100)) == timedelta(minutes=5)


def test_week_start():
    from pocketwatch.core.tracker import week_start

    thursday = datetime(2026, 12, 24).date()
    assert week_start(thursday) == datetime(2026, 12, 21).date()
    assert week_start(thursday, first_weekday=6) == datetime(2026, 12, 20).date()


def test_remove(tracker):
    web, mail = ids(tracker)
    tracker.start(web, at(0))
    tracker.start(mail, at(0))
    tracker.remove_project(web, at(10))
    assert tracker.project(web) is None and tracker.tracked_projects() == [tracker.project(mail)]
    assert tracker.today(web, at(10)) == timedelta()
    tracker.remove_project(mail, at(10))
    assert not tracker.running and tracker.startable_projects() == []


def test_least_used_color_prefers_unused(tracker):
    # Website is blue, Emails green
    assert tracker.least_used_color() == "teal"
    tracker.add_project("Docs", "teal")
    assert tracker.least_used_color() == "yellow"
    for color in COLORS:
        tracker.add_project(color, color)
    # all used: the least used one
    assert tracker.least_used_color() == "yellow"


def test_storage_round_trip(tracker):
    web, mail = ids(tracker)
    tracker.start(web, at(0))
    tracker.stop(at(10))
    tracker.start(mail, at(20))
    tracker.start(web, at(25))
    loaded = storage.from_dict(storage.to_dict(tracker, at(30)))
    assert [p.name for p in loaded.projects] == ["Website", "Emails"]
    # ended at the checkpoint
    assert not loaded.running and loaded.last_tracked == [mail, web]
    assert loaded.today(web, at(40)) == timedelta(minutes=15)
    assert loaded.today(mail, at(40)) == timedelta(minutes=10)


def test_storage_stops_session_at_checkpoint(tracker):
    web, _ = ids(tracker)
    tracker.start(web, at(0))
    data = storage.to_dict(tracker, at(7))  # last checkpoint, then the app died
    loaded = storage.from_dict(data)
    assert not loaded.running
    assert loaded.today(web, at(60)) == timedelta(minutes=7)
    loaded.start_last(at(60))
    assert loaded.session_time(at(61)) == timedelta(minutes=1)


def test_storage_drops_paused_projects():
    data = {
        "projects": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}],
        "session": {"tracked": {"a": None, "b": at(0).isoformat()}},
    }
    loaded = storage.from_dict(data)
    assert list(loaded.tracked) == ["b"] and loaded.started_at == at(0)


@pytest.mark.parametrize(
    "content",
    [
        "[]",
        "{",
        '{"projects": ["Work"]}',
        '{"session": []}',
        '{"projects": [{"id": "a", "name": 5}]}',
        '{"version": 99}',
        # naive times
        (
            '{"projects": [{"id": "a", "name": "A"}], "entries": '
            '[{"project": "a", "start": "2026-12-21T09:00", "end": "2026-12-21T10:00"}]}'
        ),
    ],
)
def test_storage_rejects_malformed_file(tmp_path, content):
    path = tmp_path / "tracker.json"
    path.write_text(content)
    with pytest.raises(ValueError):
        storage.load(path)


def test_storage_file(tmp_path, tracker):
    path = tmp_path / "sub" / "tracker.json"
    storage.save(path, tracker, at(0))
    assert [p.id for p in storage.load(path).projects] == [p.id for p in tracker.projects]
    assert storage.load(tmp_path / "missing.json").projects == []


@pytest.mark.parametrize(
    ("seconds", "text"), [(0, "0:00:00"), (59, "0:00:59"), (3600 + 62, "1:01:02"), (-5, "0:00:00")]
)
def test_clock(seconds, text):
    assert timefmt.clock(timedelta(seconds=seconds)) == text
