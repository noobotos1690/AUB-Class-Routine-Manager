"""Student dashboard panels."""

from __future__ import annotations

from datetime import date

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from ... import config
from ...services import format_date, format_time, parse_date
from .. import theme
from ..timetable import Timetable
from ..widgets import Badge, Card, LiveDot, StatCard, text
from .base import Column, Panel, Table, legend_chip


class StudentRoutinePanel(Panel):
    def __init__(self, dashboard, **kwargs) -> None:
        super().__init__(dashboard, **kwargs)
        section = dashboard.section
        sessions = self.service.sessions_for_section(
            section, getattr(self.dashboard, "department_id", None))
        label = "All sections" if section in ("All", "", None) else f"Section {section}"

        summary = Card(orientation="horizontal", padding=(dp(18), dp(12)),
                       size_hint_y=None, height=dp(66), spacing=dp(14))
        info = BoxLayout(orientation="vertical", spacing=dp(1))
        info.add_widget(text("Weekly class routine", size=theme.SIZE_MD, color=theme.INK, bold=True))
        info.add_widget(text(f"{self.service.semester()} · {label} · {len(sessions)} classes per week",
                             size=theme.SIZE_XS, color=theme.MUTED))
        summary.add_widget(info)
        summary.add_widget(Widget())
        synced = BoxLayout(size_hint=(None, 1), width=dp(292), spacing=dp(8))
        synced.add_widget(Widget())
        synced.add_widget(LiveDot(color=theme.SUCCESS))
        synced.add_widget(text("Synced with the department routine", size=theme.SIZE_XS,
                               color=theme.FAINT, halign="right"))
        summary.add_widget(synced)
        self.add(summary)

        grid_card = Card(padding=dp(8), size_hint_y=None)
        grid = Timetable(self.service, sessions)
        grid_card.height = grid.height + dp(16)
        grid_card.add_widget(grid)
        self.add(grid_card)

        legend = BoxLayout(size_hint_y=None, height=dp(24), spacing=dp(16), padding=(dp(4), 0))
        for key in config.SECTIONS:
            accent, _ = theme.SECTION_COLORS[key]
            legend.add_widget(legend_chip(accent, f"Section {key}"))
        legend.add_widget(Widget())
        legend.add_widget(text("Times shown in 12-hour format", size=theme.SIZE_XS,
                               color=theme.FAINT, halign="right"))
        self.add(legend)


class StudentTestsPanel(Panel):
    COLUMNS = (
        Column("Date", 1.0), Column("Day", 0.7), Column("Time", 1.3), Column("Course", 2.6),
        Column("Type", 1.0), Column("Room", 0.7), Column("Section", 0.7),
        Column("Teacher", 1.8),
    )

    def __init__(self, dashboard, **kwargs) -> None:
        super().__init__(dashboard, **kwargs)
        section = dashboard.section
        dept = getattr(self.dashboard, "department_id", None)
        dept_courses = {c.course_code.upper() for c in self.service.courses_for_department(dept)}
        tests = [t for t in self.service.tests
                 if (section in ("All", "", None) or t.section == section)
                 and (dept is None or t.course_code.upper() in dept_courses)]
        upcoming = [t for t in tests if parse_date(t.date) >= date.today()]

        cards = BoxLayout(size_hint_y=None, height=dp(108), spacing=dp(14))
        for label, value, hint, icon, accent, accent_bg in (
            ("Tests scheduled", str(len(tests)), "This semester", "book", theme.WARNING,
             theme.WARNING_SOFT),
            ("Upcoming", str(len(upcoming)), "From today onwards", "calendar", theme.PRIMARY,
             theme.PRIMARY_SOFT),
            ("Next test", _next_test_label(upcoming), "Date and time", "clock", theme.SUCCESS,
             theme.SUCCESS_SOFT),
        ):
            card = StatCard(label, value, hint, icon=icon, accent=accent, accent_bg=accent_bg)
            card.size_hint_x = 1
            cards.add_widget(card)
        self.add(cards)

        table = Table(self.COLUMNS, row_height=54, empty_title="No tests scheduled",
                      empty_text="Class tests added by your teachers will appear here automatically.",
                      empty_icon="book")
        self.add(table)

        rows = []
        for test in tests:
            rows.append([
                text(format_date(test.date), size=theme.SIZE_SM, color=theme.INK, bold=True),
                text(_day_name(test.date), size=theme.SIZE_SM, color=theme.MUTED),
                text(f"{format_time(test.start_time)} - {format_time(test.end_time)}",
                     size=theme.SIZE_XS + 0.5, color=theme.MUTED),
                text(f"{test.course_code} · {self.service.course_title(test.course_code)}",
                     size=theme.SIZE_SM, color=theme.TEXT, shorten=True),
                Badge(test.test_type, fg=theme.WARNING, bg=theme.WARNING_SOFT),
                text(self.service.room_code(test.room_id), size=theme.SIZE_SM, color=theme.PRIMARY,
                     bold=True),
                text(test.section, size=theme.SIZE_SM, color=theme.MUTED),
                text(self.service.teacher_name(test.teacher_id), size=theme.SIZE_SM,
                     color=theme.TEXT, shorten=True),
            ])
        table.set_rows(rows)


def _day_name(value: str) -> str:
    try:
        return parse_date(value).strftime("%a")
    except Exception:  # noqa: BLE001
        return ""


def _next_test_label(tests) -> str:
    if not tests:
        return "—"
    first = sorted(tests, key=lambda test: (test.date, test.start_time))[0]
    return format_date(first.date)[:6]
