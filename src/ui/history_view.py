# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 The Pocketwatch Contributors

"""Tracked projects of a day or a week, with a switcher between them."""

from datetime import date, timedelta

from gi.repository import Adw, GObject, Gtk

from ..core import timefmt
from ..core.tracker import Interval, Project, day_start, local_now, week_start
from . import dates
from .colors import DotRow
from .lifetime import connect_weak
from .session import Session
from .times_dialog import TimesDialog

# days or weeks in the switcher
_SHOWN = 3
_NARROW_TOGGLE = 56


def _week_text(first: date) -> str:
    """Single-line: "20 – 26 Dec", or "30 Nov – 6 Dec" across months."""
    last = first + timedelta(days=6)
    return _("{first} – {last}").format(
        first=dates.day_text(first, "%-e" if first.month == last.month else "%-e %b"),
        last=dates.day_text(last, "%-e %b"),
    )


def _widest_week_chars() -> int:
    # every week starting on the 28th spans two months
    year = local_now().year
    return max(len(_week_text(date(year, month, 28))) for month in range(1, 13))


class _TotalRow(DotRow):
    """A project's total; updated in place, as rebuilding every second breaks clicks."""

    def __init__(self):
        self.time_label = Gtk.Label(css_classes=["numeric"])
        super().__init__("document-edit-symbolic", self.time_label)


@Gtk.Template(resource_path="/io/github/p3732/pocketwatch/ui/history_view.ui")
class HistoryView(Adw.Bin):
    __gtype_name__ = "PocketwatchHistoryView"

    switcher = Gtk.Template.Child()
    toggles = Gtk.Template.Child()
    calendar = Gtk.Template.Child()
    picker = Gtk.Template.Child()
    current_button = Gtk.Template.Child()
    title_label = Gtk.Template.Child()
    stack = Gtk.Template.Child()
    empty_page = Gtk.Template.Child()
    project_list = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._session: Session | None = None
        self._weekly = False
        self._selected = local_now().date()
        self._showing_picker = False
        self._following_today = True
        self._rows: dict[str, _TotalRow] = {}
        # per toggle: two labels while narrow, else one
        self._toggle_labels: dict[int, tuple[Gtk.Label, Gtk.Label, Gtk.Label]] = {}
        self._toggle_boxes: list[Gtk.Box] = []
        self._shown: list[date] = []
        for index in range(_SHOWN):
            first = Gtk.Label(css_classes=["caption-heading"])
            last = Gtk.Label(css_classes=["caption"])
            single = Gtk.Label(visible=False, margin_start=6, margin_end=6)
            box = Gtk.Box(
                orientation=Gtk.Orientation.VERTICAL,
                valign=Gtk.Align.CENTER,
                width_request=_NARROW_TOGGLE,
            )
            for label in (first, last, single):
                box.append(label)
            self._toggle_labels[index] = (first, last, single)
            self._toggle_boxes.append(box)
            self.toggles.add(Adw.Toggle(name=str(index), child=box))
        self._narrow = True
        # set by the window's breakpoint
        self.props.narrow = False
        # refresh() skips hidden views
        self.connect("map", lambda *_: self.refresh())

    def setup(self, session: Session, weekly: bool) -> None:
        self._session = session
        self._weekly = weekly
        # daily and weekly switchers alike wide
        for _first, _last, single in self._toggle_labels.values():
            single.set_width_chars(_widest_week_chars())
        self._select(local_now().date())

    def refresh(self, ticking: bool = False) -> None:
        """Only if visible; when ticking, only if showing the present."""
        if self._session is None:
            return
        now = local_now()
        if self._following_today and self._selected != self._start(now.date()):
            self._select(now.date())  # past midnight
            return
        if not self.get_mapped():
            return
        since, until = self._frame(self._selected)
        if ticking and not since <= now < until:
            return
        tracker = self._session.tracker
        spans = tracker.intervals(since, until, now)
        if list(spans) != list(self._rows):
            self.project_list.remove_all()
            self._rows = {}
            for project_id in spans:
                row = _TotalRow()
                connect_weak(row, "activated", self._on_row_activated, project_id)
                self._rows[project_id] = row
                self.project_list.append(row)
        for project_id, project_spans in spans.items():
            time = sum((end - start for start, end in project_spans), timedelta())
            self._update_row(tracker.project(project_id), project_spans, time)
        self.stack.set_visible_child_name("list" if spans else "empty")

    def _update_row(self, project: Project, spans: list[Interval], time: timedelta) -> None:
        row = self._rows[project.id]
        row.show_project(project)
        row.time_label.set_label(timefmt.clock(time))
        if self._weekly:
            days = sorted({start.astimezone().date() for start, _end in spans})
            row.set_subtitle(_(", ").join(dates.day_text(day, "%a") for day in days))

    # selection

    def _step(self) -> timedelta:
        return timedelta(weeks=1) if self._weekly else timedelta(days=1)

    def _frame(self, day: date):
        return day_start(day), day_start(day + self._step())

    def _start(self, day: date) -> date:
        return week_start(day, dates.first_weekday()) if self._weekly else day

    def _select(self, day: date) -> None:
        """Centered, but without future: the present is the last entry."""
        current = self._start(local_now().date())
        self._selected = min(self._start(day), current)
        self._following_today = self._selected == current
        self.current_button.set_sensitive(not self._following_today)
        first_shown = min(self._selected - self._step(), current - (_SHOWN - 1) * self._step())
        self._shown = [first_shown + index * self._step() for index in range(_SHOWN)]
        for index, (first, last, single) in self._toggle_labels.items():
            shown = self._shown[index]
            if self._weekly:
                first.set_label(dates.day_text(shown, "%-e %b"))
                last.set_label(dates.day_text(shown + timedelta(days=6), "%-e %b"))
                single.set_label(_week_text(shown))
            else:
                first.set_label(dates.day_text(shown, "%a"))
                last.set_label(dates.day_text(shown, "%-e %b"))
                # TRANSLATORS: a day in the switcher, like "Sat, 19 Dec"
                single.set_label(dates.day_text(shown, _("%a, %-e %b")))
        self.toggles.set_active_name(str(self._shown.index(self._selected)))
        self.title_label.set_label(self._title())
        self.refresh()

    def _title(self) -> str:
        if not self._weekly:
            return dates.day_text(self._selected, "%A, %-e %B %Y")
        last = self._selected + timedelta(days=6)
        # TRANSLATORS: a week, like "21 – 27 December 2026"
        return _("{first} – {last}").format(
            first=dates.day_text(self._selected, "%-e %B"),
            last=dates.day_text(last, "%-e %B %Y"),
        )

    def open_times(self, project_id: str | None = None, adding: bool = False) -> None:
        since, until = self._frame(self._selected)
        TimesDialog(self._session, since, until, project_id, adding).present(self)

    def _on_row_activated(self, _row, project_id: str) -> None:
        self.open_times(project_id)

    @Gtk.Template.Callback()
    def on_toggle_changed(self, *_args) -> None:
        # adding toggles activates the first one
        name = self.toggles.get_active_name()
        if name and self._shown and self._shown[int(name)] != self._selected:
            self._select(self._shown[int(name)])

    @GObject.Property(type=bool, default=False)
    def narrow(self) -> bool:
        """Two-line switcher labels and a compact placeholder."""
        return self._narrow

    @narrow.setter
    def narrow(self, narrow: bool) -> None:
        self._narrow = narrow
        if narrow:
            self.empty_page.add_css_class("compact")
        else:
            self.empty_page.remove_css_class("compact")
        for box in self._toggle_boxes:
            box.set_size_request(_NARROW_TOGGLE if narrow else -1, -1)
        for first, last, single in self._toggle_labels.values():
            first.set_visible(narrow)
            last.set_visible(narrow)
            single.set_visible(not narrow)

    @Gtk.Template.Callback()
    def on_current_clicked(self, *_args) -> None:
        self._select(local_now().date())

    @Gtk.Template.Callback()
    def on_picker_shown(self, *_args) -> None:
        self._showing_picker = True
        self.calendar.set_date(dates.to_glib(self._selected))
        self._showing_picker = False

    @Gtk.Template.Callback()
    def on_day_selected(self, *_args) -> None:
        if not self._showing_picker:
            self.picker.popdown()
            self._select(dates.from_glib(self.calendar.get_date()))
