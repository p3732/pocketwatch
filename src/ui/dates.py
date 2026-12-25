# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Localized dates and times: texts via GLib, conventions from the C locale."""

import ctypes
import locale
import re
from datetime import date, datetime, time
from functools import cache

from gi.repository import GLib


def to_glib(day: date) -> GLib.DateTime:
    """Local midnight."""
    return GLib.DateTime.new_local(day.year, day.month, day.day, 0, 0, 0)


def from_glib(time: GLib.DateTime) -> date:
    return date(time.get_year(), time.get_month(), time.get_day_of_month())


def day_text(day: date, pattern: str) -> str:
    """`pattern` as for GLib.DateTime.format."""
    return to_glib(day).format(pattern)


@cache
def first_weekday() -> int:
    """0 is Monday, 6 Sunday; from glibc as in GtkCalendar, else Monday."""
    try:
        libc = ctypes.CDLL(None)
        libc.nl_langinfo.restype = ctypes.c_void_p
        # _NL_TIME_WEEK_1STDAY, _NL_TIME_FIRST_WEEKDAY
        origin = libc.nl_langinfo(0x20066)
        first = ctypes.cast(libc.nl_langinfo(0x20068), ctypes.POINTER(ctypes.c_ubyte))[0]
    except OSError, AttributeError, TypeError, ValueError:  # no glibc
        return 0
    sunday_based = {19971130: 0, 19971201: 1}.get(origin)
    if sunday_based is None or not 1 <= first <= 7:
        return 0
    return (sunday_based + first - 2) % 7


@cache
def twelve_hours() -> bool:
    try:
        pattern = locale.nl_langinfo(locale.T_FMT)
    except AttributeError, locale.Error:
        return False
    return any(part in pattern for part in ("%r", "%I", "%l", "%p"))


def month_first() -> bool:
    try:
        return locale.nl_langinfo(locale.D_FMT).startswith(("%m", "%-m", "%D"))
    except AttributeError, locale.Error:
        return False


def time_text(time: datetime) -> str:
    pattern = "%-l:%M %p" if twelve_hours() else "%H:%M"
    return GLib.DateTime.new_from_unix_local(time.timestamp()).format(pattern)


def span_text(start: datetime, end: datetime) -> str:
    return f"{time_text(start)} – {time_text(end)}"


def last_tracked_text(interval: tuple[datetime, datetime | None] | None, today: date) -> str:
    if interval is None:
        return ""
    start, end = interval
    if end is None:
        return _("Tracking since {time}").format(time=time_text(start))
    day = end.astimezone().date()
    if day == today:
        return _("Last tracked today")
    if (today - day).days == 1:
        return _("Last tracked yesterday")
    pattern = "%-e %b" if day.year == today.year else "%-e %b %Y"
    # TRANSLATORS: {date} is like "19 Dec", or "19 Dec 2025" in other years
    return _("Last tracked {date}").format(date=day_text(day, pattern))


def parse_time(text: str, day: date) -> datetime | None:
    """`H:MM` or `H.MM`, optionally with AM/PM, on `day`, local; None if invalid."""
    match = re.fullmatch(r"\s*(\d{1,2})[:.](\d{2})\s*(\S+)?\s*", text)
    if match is None:
        return None
    hour, minute, suffix = int(match[1]), int(match[2]), match[3]
    if suffix is not None:
        pm = _meridiem(suffix)
        if pm is None or not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if pm else 0)
    if hour > 23 or minute > 59:
        return None
    return datetime.combine(day, time(hour, minute)).astimezone()


def _meridiem(text: str) -> bool | None:
    """True for PM, False for AM, in the locale or English; None otherwise."""
    text = text.casefold()
    for pm, hour in [(False, 0), (True, 12)]:
        local = GLib.DateTime.new_local(2000, 1, 1, hour, 0, 0).format("%p").casefold()
        if text in (local, "pm" if pm else "am"):
            return pm
    return None
