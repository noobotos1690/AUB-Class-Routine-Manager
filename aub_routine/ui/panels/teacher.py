"""Teacher dashboard panels."""

from __future__ import annotations

from datetime import date, timedelta

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from ... import config
from ...models import ClassTest
from ...services import format_date, format_time
from .. import theme
from ..modals import FormModal
from ..timetable import Timetable
from ..widgets import (AppButton, Badge, Card, SegmentedControl,
                       text, vcenter)
from .base import Column, Panel, Table, legend_chip, toolbar


class TeacherPanel(Panel):
    @property
    def teacher_id(self) -> str:
        return self.dashboard.teacher_id


class MySchedulePanel(TeacherPanel):
    def __init__(self, dashboard, **kwargs) -> None:
        super().__init__(dashboard, **kwargs)
        teacher_id = self.teacher_id
        sessions = self.service.sessions_for_teacher(teacher_id)
        courses = {session.course_code for session in sessions}
        sections = {session.section for session in sessions}

        teacher = self.service.teacher(teacher_id)
        heading = Card(orientation="vertical", padding=dp(18), spacing=dp(4),
                       size_hint_y=None, height=dp(92))
        top = BoxLayout(size_hint_y=None, height=dp(28))
        top.add_widget(text(teacher.name if teacher else "No teacher selected",
                            size=theme.SIZE_LG, color=theme.INK, bold=True))
        top.add_widget(Widget())
        top.add_widget(Badge(teacher.designation if teacher else "—", fg=theme.PRIMARY,
                             bg=theme.PRIMARY_SOFT))
        heading.add_widget(top)
        heading.add_widget(text(
            f"{len(sessions)} classes per week · {_plural(len(courses), 'course')} · "
            f"{_plural(len(sections), 'section')}",
            size=theme.SIZE_SM, color=theme.MUTED))
        self.add(heading)

        grid_card = Card(padding=dp(8), size_hint_y=None)
        grid = Timetable(self.service, sessions)
        grid_card.height = grid.height + dp(16)
        grid_card.add_widget(grid)
        self.add(grid_card)

        legend = BoxLayout(size_hint_y=None, height=dp(24), spacing=dp(16), padding=(dp(4), 0))
        for section in config.SECTIONS:
            accent, _ = theme.SECTION_COLORS[section]
            legend.add_widget(legend_chip(accent, f"Section {section}"))
        self.add(legend)


class ClassTestsPanel(TeacherPanel):
    COLUMNS = (
        Column("Date", 0.9), Column("Day", 0.7), Column("Time", 1.25), Column("Course", 2.3),
        Column("Type", 1.0), Column("Room", 0.7), Column("Sec", 0.55),
        Column("", None, "right", width=120),
    )

    def __init__(self, dashboard, **kwargs) -> None:
        super().__init__(dashboard, **kwargs)
        bar = toolbar(height=46)
        bar.add_widget(text("Class tests you have scheduled for your courses.",
                            size=theme.SIZE_SM, color=theme.MUTED, shorten=True))
        bar.add_widget(Widget())
        add = AppButton(text="Add class test", icon_name="plus", variant="primary", width=dp(150))
        add.size_hint_y = 1
        add.bind(on_release=lambda *_: self._open_form())
        bar.add_widget(add)
        self.add(bar)

        self.table = Table(self.COLUMNS, row_height=58, empty_title="No class tests yet",
                           empty_text="Add a test date, time and room; students will see it in their routine.",
                           empty_icon="book")
        self.add(self.table)
        self._render()

    def _render(self) -> None:
        rows = []
        for test in self.service.tests_for_teacher(self.teacher_id):
            rows.append([
                text(format_date(test.date), size=theme.SIZE_SM, color=theme.INK, bold=True),
                text(test.date and _day_name(test.date), size=theme.SIZE_SM, color=theme.MUTED),
                text(f"{format_time(test.start_time)} - {format_time(test.end_time)}",
                     size=theme.SIZE_XS + 0.5, color=theme.MUTED),
                text(f"{test.course_code} · {self.service.course_title(test.course_code)}",
                     size=theme.SIZE_SM, color=theme.TEXT, shorten=True),
                Badge(test.test_type, fg=theme.WARNING, bg=theme.WARNING_SOFT),
                text(self.service.room_code(test.room_id), size=theme.SIZE_SM, color=theme.PRIMARY,
                     bold=True),
                text(test.section, size=theme.SIZE_SM, color=theme.MUTED),
                _actions(
                    _action("Edit", "secondary", 52, lambda t=test: self._open_form(t)),
                    _action("Delete", "danger", 60, lambda t=test: self._delete(t)),
                ),
            ])
        self.table.set_rows(rows)

    # -------------------------------------------------------------------- form
    def _open_form(self, test: ClassTest | None = None) -> None:
        teacher = self.service.teacher(self.teacher_id)
        courses_taught = sorted({s.course_code for s in self.service.sessions_for_teacher(self.teacher_id)})
        course_options = self.service.course_options()
        default_course = test.course_code if test else (
            courses_taught[0] if courses_taught else (course_options[0][0] if course_options else ""))
        default_date = test.date if test else (date.today() + timedelta(days=1)).isoformat()

        fields = [
            {"key": "course_code", "label": "Course", "type": "select", "required": True,
             "options": course_options, "value": default_course},
            {"key": "section", "label": "Section", "type": "select", "required": True,
             "options": [(value, f"Section {value}") for value in config.SECTIONS],
             "value": test.section if test else "A"},
            {"key": "test_type", "label": "Test type", "type": "select", "required": True,
             "options": [(value, value) for value in config.TEST_TYPES],
             "value": test.test_type if test else "Class Test"},
            {"key": "room_id", "label": "Room", "type": "select", "required": True,
             "options": self.service.room_options(active_only=True),
             "value": test.room_id if test else
             (self.service.room_options(active_only=True) or [("", "")])[0][0]},
            {"key": "date", "label": "Date", "required": True, "placeholder": "YYYY-MM-DD",
             "value": default_date, "hint": "Sunday to Friday only; Saturday is the off day."},
            {"key": "start_time", "label": "Start time", "required": True, "placeholder": "10:00",
             "value": test.start_time if test else "10:00"},
            {"key": "end_time", "label": "End time", "required": True, "placeholder": "11:00",
             "value": test.end_time if test else "11:00"},
            {"key": "notes", "label": "Notes for students", "multiline": True,
             "placeholder": "Syllabus covered, allowed materials...",
             "value": test.notes if test else ""},
            {"key": "semester", "label": "Semester", "required": True,
             "value": test.semester if test else self.service.semester()},
        ]
        FormModal(
            title="Edit class test" if test else "Add class test",
            subtitle=f"Invigilator: {teacher.name if teacher else '—'}",
            fields=fields,
            rows=[["course_code"], ["section", "test_type"], ["room_id", "date"],
                  ["start_time", "end_time"], ["notes"], ["semester"]],
            submit_label="Save test",
            height=790,
            danger=("Delete", lambda: self._delete(test)) if test else None,
            on_submit=lambda values: self._save(values, test),
        ).open()

    def _save(self, values: dict[str, str], test: ClassTest | None) -> None:
        values = dict(values)
        values["teacher_id"] = self.teacher_id
        if not values.get("semester"):
            values["semester"] = self.service.semester()
        self.service.save_test(values, test.test_id if test else None)
        self.notify(f"Class test {'updated' if test else 'added'}.")
        self.dashboard.rebuild()

    def _delete(self, test: ClassTest) -> None:
        def run() -> None:
            try:
                self.service.delete_test(test.test_id)
            except Exception as exc:  # noqa: BLE001
                self.notify(str(exc), kind="error", duration=6)
                return
            self.notify("Test removed.")
            self.dashboard.rebuild()

        self.confirm("Delete test",
                     f"Delete the {test.test_type} for {test.course_code} on {format_date(test.date)}?",
                     run)


class AllTestsPanel(TeacherPanel):
    COLUMNS = (
        Column("Date", 0.95), Column("Time", 1.25), Column("Course", 2.4), Column("Type", 1.0),
        Column("Sec", 0.55), Column("Room", 0.7), Column("Teacher", 1.8),
    )

    def __init__(self, dashboard, **kwargs) -> None:
        super().__init__(dashboard, **kwargs)
        bar = toolbar(height=46)
        toggle = SegmentedControl(options=(("all", "All tests"), ("mine", "My tests")),
                                  value="all")
        toggle.width = dp(190)
        toggle.on_change = self._filter
        bar.add_widget(toggle)
        bar.add_widget(Widget())
        bar.add_widget(text("Consolidated test routine · published to students",
                            size=theme.SIZE_XS, color=theme.FAINT, halign="right"))
        self.add(bar)

        self.table = Table(self.COLUMNS, row_height=54, empty_title="No tests scheduled",
                           empty_text="Once teachers add class tests they appear in this consolidated list.",
                           empty_icon="book")
        self.add(self.table)
        self._render("all")

    def _filter(self, value: str) -> None:
        self._render(value)

    def _render(self, mode: str) -> None:
        tests = self.service.tests
        if mode == "mine":
            tests = [test for test in tests if test.teacher_id == self.teacher_id]
        rows = []
        for test in tests:
            mine = test.teacher_id == self.teacher_id
            rows.append([
                text(format_date(test.date), size=theme.SIZE_SM, color=theme.INK, bold=True),
                text(f"{format_time(test.start_time)} - {format_time(test.end_time)}",
                     size=theme.SIZE_XS + 0.5, color=theme.MUTED),
                text(f"{test.course_code} · {self.service.course_title(test.course_code)}",
                     size=theme.SIZE_SM, color=theme.TEXT, shorten=True),
                Badge(test.test_type, fg=theme.WARNING, bg=theme.WARNING_SOFT),
                text(test.section, size=theme.SIZE_SM, color=theme.MUTED),
                text(self.service.room_code(test.room_id), size=theme.SIZE_SM, color=theme.PRIMARY,
                     bold=True),
                _teacher_cell(self.service.teacher_name(test.teacher_id), mine),
            ])
        self.table.set_rows(rows)


# --------------------------------------------------------------------------- helpers
def _plural(count: int, word: str) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def _teacher_cell(name: str, mine: bool) -> BoxLayout:
    box = BoxLayout()
    box.add_widget(text(name, size=theme.SIZE_SM,
                        color=theme.PRIMARY if mine else theme.TEXT, bold=mine, shorten=True))
    return box


def _day_name(value: str) -> str:
    try:
        return date.fromisoformat(value).strftime("%a")
    except ValueError:
        return ""


def _action(label: str, variant: str, width: float, callback) -> AppButton:
    button = AppButton(text=label, variant=variant, small=True, width=dp(width), height=dp(30))
    button.size_hint_y = None
    button.bind(on_release=lambda *_: callback())
    return button


def _actions(*buttons: AppButton) -> BoxLayout:
    box = BoxLayout(size_hint=(None, 1), width=dp(118), spacing=dp(4))
    box.add_widget(Widget())
    for button in buttons:
        box.add_widget(vcenter(button))
    return box
