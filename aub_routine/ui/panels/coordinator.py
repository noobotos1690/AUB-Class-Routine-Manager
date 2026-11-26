"""Course Coordinator dashboard panels."""

from __future__ import annotations

from datetime import date

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from ... import config
from ...models import Course, Room, Session, Teacher
from ...services import (ValidationError, format_date, format_time)
from .. import theme
from ..modals import FormModal
from ..timetable import SlotBar, Timetable
from ..widgets import (AppButton, Avatar, Badge, Card, Divider, EmptyState,
                       LiveDot, SearchBox, SegmentedControl, StatCard, VSpace, text, vcenter)
from .base import Column, Panel, Table, legend_chip, row_actions, toolbar


def _initials(name: str) -> str:
    parts = [part for part in name.replace("Dr.", "").replace("Md.", "").split() if part]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def _small_action(label: str, variant: str, width: float, callback) -> AppButton:
    button = AppButton(text=label, variant=variant, small=True, width=dp(width), height=dp(30))
    button.size_hint_y = None
    button.bind(on_release=lambda *_: callback())
    return button


# --------------------------------------------------------------------------- overview
class OverviewPanel(Panel):
    def __init__(self, dashboard, **kwargs) -> None:
        super().__init__(dashboard, **kwargs)
        dept = getattr(dashboard, "department_id", None)
        stats = self.service.stats(dept)
        context = self.service.time_context()

        # ------------------------------------------------------------- stat cards
        cards = BoxLayout(size_hint_y=None, height=dp(104), spacing=dp(14))
        for label, value, hint, icon, accent, accent_bg in (
            ("Teachers", str(stats["teachers"]), "CSE faculty on record", "users",
             theme.PRIMARY, theme.PRIMARY_SOFT),
            ("Weekly classes", str(stats["sessions"]), f"{stats['courses']} active courses", "calendar",
             theme.SUCCESS, theme.SUCCESS_SOFT),
            ("Rooms", str(stats["rooms"]), f"{stats['labs']} labs · {stats['active_rooms']} in service", "door",
             theme.WARNING, theme.WARNING_SOFT),
            ("Tests scheduled", str(stats["tests"]), "Across all sections", "book",
             "#7C3AED", "#F3E8FF"),
        ):
            card = StatCard(label, value, hint, icon=icon, accent=accent, accent_bg=accent_bg)
            card.size_hint_x = 1
            cards.add_widget(card)
        self.add(cards)

        # ------------------------------------------------------- today + rooms
        columns = BoxLayout(size_hint_y=None, spacing=dp(16))
        columns.height = dp(392)
        columns.add_widget(self._today_card(context, ratio=1.45))
        self._rooms_card = self._rooms_card(context["stamp"])
        self._rooms_card.size_hint_x = 1.0
        columns.add_widget(self._rooms_card)
        self.add(columns)

        # ---------------------------------------------------------- upcoming tests
        self.add(self._tests_card())

        Clock.schedule_once(lambda *_: self._refresh_rooms(context), 0)

    # ------------------------------------------------------------------- cards
    def _today_card(self, context, ratio: float = 1.0) -> Card:
        card = Card(orientation="vertical", padding=dp(18), spacing=dp(6),
                    size_hint_y=None, height=dp(392))
        card.size_hint_x = ratio
        header = BoxLayout(size_hint_y=None, height=dp(30))
        header.add_widget(text("Today's classes", size=theme.SIZE_MD, color=theme.INK, bold=True))
        day_label = str(context["day"])
        header.add_widget(text(day_label, size=theme.SIZE_XS + 0.5, color=theme.FAINT,
                               halign="right"))
        card.add_widget(header)

        box = BoxLayout(orientation="vertical", spacing=dp(2), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        card.add_widget(box)

        teaching = context["teaching_day"]
        dept = getattr(self.dashboard, "department_id", None)
        if teaching:
            sessions = [s for s in self.service.sessions_for_department(dept)
                        if s.day == day_label]
            caption = f"{len(sessions)} class{'es' if len(sessions) != 1 else ''} scheduled"
        else:
            next_day = config.DAYS[0]
            sessions = [s for s in self.service.sessions_for_department(dept)
                        if s.day == next_day]
            caption = f"No classes today · next teaching day is {next_day}"

        if not sessions:
            box.add_widget(EmptyState(
                "No classes scheduled",
                "Add classes from the Weekly routine tab.",
                icon="calendar",
            ))
            return card

        visible = sessions[:5]
        for session in visible:
            row = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
            time_box = BoxLayout(orientation="vertical", size_hint_x=None, width=dp(58))
            time_box.add_widget(Widget(size_hint_y=1))
            time_box.add_widget(text(format_time(session.start_time), size=10.5, color=theme.INK,
                                     bold=True, size_hint_y=None, height=dp(16)))
            time_box.add_widget(text(format_time(session.end_time), size=9, color=theme.FAINT,
                                     size_hint_y=None, height=dp(13)))
            time_box.add_widget(Widget(size_hint_y=1))
            row.add_widget(time_box)

            info = BoxLayout(orientation="vertical", spacing=0)
            info.add_widget(text(f"{session.course_code} · {self.service.course_title(session.course_code)}",
                                 size=theme.SIZE_SM, color=theme.TEXT, bold=True, shorten=True))
            info.add_widget(text(f"Section {session.section} · {self.service.teacher_name(session.teacher_id)}",
                                 size=theme.SIZE_XS, color=theme.MUTED, shorten=True))
            row.add_widget(info)

            room = Badge(self.service.room_code(session.room_id), fg=theme.PRIMARY,
                         bg=theme.PRIMARY_SOFT)
            row.add_widget(vcenter(room))
            box.add_widget(row)

        if len(sessions) > len(visible):
            box.add_widget(text(f"+ {len(sessions) - len(visible)} more classes",
                                size=theme.SIZE_XS, color=theme.FAINT,
                                size_hint_y=None, height=dp(18)))

        card.add_widget(Widget())
        card.add_widget(text(caption, size=theme.SIZE_XS, color=theme.FAINT,
                             size_hint_y=None, height=dp(16)))
        return card

    def _rooms_card(self, stamp: str) -> Card:
        card = Card(orientation="vertical", padding=dp(18), spacing=dp(4),
                    size_hint_y=None, height=dp(392))
        header = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(6))
        header.add_widget(text("Room availability", size=theme.SIZE_MD, color=theme.INK, bold=True))
        header.add_widget(Widget())
        header.add_widget(LiveDot(color=theme.SUCCESS))
        card.add_widget(header)
        self._rooms_meta = text(f"Updated {stamp}", size=theme.SIZE_XS, color=theme.FAINT,
                                size_hint_y=None, height=dp(16))
        card.add_widget(self._rooms_meta)
        card.add_widget(VSpace(4))
        self._rooms_box = BoxLayout(orientation="vertical", spacing=dp(2), size_hint_y=None)
        self._rooms_box.bind(minimum_height=self._rooms_box.setter("height"))
        card.add_widget(self._rooms_box)
        card.add_widget(Widget())
        link = AppButton(text="Room status board", variant="ghost", small=True, height=dp(28),
                         width=dp(150))
        link.size_hint_y = None
        link.bind(on_release=lambda *_: self.dashboard.show("rooms_status"))
        card.add_widget(link)
        return card

    def _tests_card(self) -> Card:
        card = Card(orientation="vertical", padding=dp(18), spacing=dp(0),
                    size_hint_y=None, height=dp(228))
        header = BoxLayout(size_hint_y=None, height=dp(30))
        header.add_widget(text("Upcoming tests", size=theme.SIZE_MD, color=theme.INK, bold=True))
        header.add_widget(text("Next 5", size=theme.SIZE_XS, color=theme.FAINT, halign="right"))
        card.add_widget(header)
        card.add_widget(VSpace(4))

        dept = getattr(self.dashboard, "department_id", None)
        tests = self.service.tests_for_department(dept)
        upcoming = [t for t in tests
                    if __import__("datetime").date.fromisoformat(t.date)
                    >= __import__("datetime").date.today()][:5]
        if not tests:
            card.add_widget(EmptyState("No upcoming tests", "Teachers can add class tests from their dashboard.",
                                       icon="book"))
            return card
        for test in tests:
            row = BoxLayout(size_hint_y=None, height=dp(32), spacing=dp(10))
            row.add_widget(text(format_date(test.date), size=10.5, color=theme.INK, bold=True,
                                size_hint_x=None, width=dp(78)))
            row.add_widget(text(format_time(test.start_time), size=10.5, color=theme.MUTED,
                                size_hint_x=None, width=dp(66)))
            row.add_widget(text(f"{test.course_code}  ·  {self.service.course_title(test.course_code)}",
                                size=theme.SIZE_XS + 0.5, color=theme.TEXT, shorten=True))
            row.add_widget(vcenter(Badge(test.test_type, fg=theme.WARNING, bg=theme.WARNING_SOFT)))
            row.add_widget(text(self.service.room_code(test.room_id), size=10.5, color=theme.PRIMARY,
                                bold=True, halign="right", size_hint_x=None, width=dp(48)))
            card.add_widget(row)
        return card

    # ------------------------------------------------------------------ refresh
    def _refresh_rooms(self, context) -> None:
        self._rooms_box.clear_widgets()
        statuses = self.service.room_statuses()
        statuses.sort(key=lambda item: (item.state != "Occupied", item.room.room_code))
        for status in statuses[:6]:
            row = BoxLayout(size_hint_y=None, height=dp(41), spacing=dp(8))
            row.add_widget(text(status.room.room_code, size=theme.SIZE_SM, color=theme.INK, bold=True,
                                size_hint_x=None, width=dp(52)))
            color, bg = {
                "Occupied": (theme.DANGER, theme.DANGER_SOFT),
                "Available": (theme.SUCCESS, theme.SUCCESS_SOFT),
                "Maintenance": (theme.WARNING, theme.WARNING_SOFT),
            }[status.state]
            row.add_widget(vcenter(Badge(status.state, fg=color, bg=bg)))
            row.add_widget(text(status.next_label, size=theme.SIZE_XS, color=theme.MUTED,
                                shorten=True))
            self._rooms_box.add_widget(row)
        self._rooms_meta.text = f"Updated {context['stamp']} · refreshes every 30s"

    def on_tick(self) -> None:
        self._refresh_rooms(self.service.time_context())


# --------------------------------------------------------------------------- teachers
class TeachersPanel(Panel):
    COLUMNS = (
        Column("Teacher", 2.5), Column("ID", 0.7), Column("Email", 2.0),
        Column("Phone", 1.2), Column("Load", 0.9), Column("", None, "right", width=124),
    )

    def __init__(self, dashboard, **kwargs) -> None:
        super().__init__(dashboard, **kwargs)
        load = self._load_map()

        bar = toolbar(height=46)
        search = SearchBox(hint="Search teachers...")
        search.on_text = self._filter
        bar.add_widget(search)
        bar.add_widget(Widget())
        if self.can("manage_routine"):
            add = AppButton(text="Add teacher", icon_name="plus", variant="primary",
                            width=dp(140))
            add.size_hint_y = 1
            add.bind(on_release=lambda *_: self._open_form())
            bar.add_widget(add)
        self.add(bar)

        self.table = Table(self.COLUMNS, row_height=62, empty_title="No teachers yet",
                           empty_text="Add the first faculty member to start building the routine.",
                           empty_icon="users")
        self.add(self.table)

        self._rows_data = []
        dept = getattr(self.dashboard, "department_id", None)
        for teacher in self.service.teachers_for_department(dept):
            self._rows_data.append(self._build_row(teacher, load.get(teacher.teacher_id, 0)))
        self.table.set_rows(self._rows_data)
        self._search = search

    def _load_map(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for session in self.service.sessions:
            counts[session.teacher_id] = counts.get(session.teacher_id, 0) + 1
        return counts

    def _build_row(self, teacher: Teacher, load: int):
        identity = BoxLayout(spacing=dp(10), size_hint_x=1)
        identity.add_widget(vcenter(Avatar(initials=_initials(teacher.name),
                                           bg=theme.PRIMARY_SOFT, fg=theme.PRIMARY)))
        info = BoxLayout(orientation="vertical", spacing=0)
        info.add_widget(text(teacher.name, size=theme.SIZE_SM + 0.5, color=theme.INK, bold=True,
                             shorten=True))
        info.add_widget(text(teacher.designation, size=theme.SIZE_XS, color=theme.MUTED, shorten=True))
        identity.add_widget(info)
        return [
            identity,
            teacher.teacher_id,
            teacher.email,
            teacher.phone,
            Badge(f"{load} classes", fg=theme.PRIMARY, bg=theme.PRIMARY_SOFT),
            row_actions(
                _small_action("Edit", "secondary", 52, lambda: self._open_form(teacher)),
                _small_action("Delete", "danger", 60, lambda: self._delete(teacher)),
            ),
        ]

    def _filter(self, query: str) -> None:
        needle = query.strip().casefold()
        rows = []
        load = self._load_map()
        dept = getattr(self.dashboard, "department_id", None)
        for teacher in self.service.teachers_for_department(dept):
            haystack = f"{teacher.name} {teacher.email} {teacher.teacher_id} {teacher.designation}".casefold()
            if needle and needle not in haystack:
                continue
            rows.append(self._build_row(teacher, load.get(teacher.teacher_id, 0)))
        self.table.set_rows(rows)

    # -------------------------------------------------------------------- forms
    def _open_form(self, teacher: Teacher | None = None) -> None:
        fields = [
            {"key": "name", "label": "Full name", "required": True,
             "placeholder": "e.g. Dr. Md. Rafiqul Islam",
             "value": teacher.name if teacher else ""},
            {"key": "designation", "label": "Designation", "type": "select", "required": True,
             "options": [(value, value) for value in config.DESIGNATIONS],
             "value": teacher.designation if teacher else "Lecturer"},
            {"key": "department_id", "label": "Department", "type": "select",
             "required": True,
             "options": self.service.department_options(active_only=True),
             "value": teacher.department_id if teacher else
             (getattr(self.dashboard, "department_id", None) or "D-001")},
            {"key": "email", "label": "Email", "required": True,
             "placeholder": "name@aub.edu.bd", "value": teacher.email if teacher else ""},
            {"key": "phone", "label": "Phone", "required": True,
             "placeholder": "01XXX-XXXXXX", "value": teacher.phone if teacher else ""},
        ]
        FormModal(
            title="Edit teacher" if teacher else "Add teacher",
            subtitle="Contact details appear on the coordinator's teacher directory.",
            fields=fields,
            rows=[["name"], ["designation", "department_id"], ["email"], ["phone"]],
            submit_label="Save teacher",
            height=480,
            danger=("Delete", lambda: self._delete(teacher)) if teacher else None,
            on_submit=lambda values: self._save(values, teacher),
        ).open()

    def _save(self, values: dict[str, str], teacher: Teacher | None) -> None:
        self.service.save_teacher(values, teacher.teacher_id if teacher else None)
        self.notify(f"Teacher {'updated' if teacher else 'added'} successfully.")
        self.dashboard.rebuild()

    def _delete(self, teacher: Teacher) -> None:
        def run() -> None:
            try:
                self.service.delete_teacher(teacher.teacher_id)
            except (ValidationError, Exception) as exc:  # noqa: BLE001
                self.notify(str(exc), kind="error", duration=6)
                return
            self.notify(f"{teacher.name} deleted.")
            self.dashboard.rebuild()

        self.confirm("Delete teacher", f"Delete {teacher.name}? This cannot be undone.", run)


# ------------------------------------------------------------------------------ rooms
class RoomsPanel(Panel):
    COLUMNS = (
        Column("Room", 1.0), Column("Type", 0.9), Column("Capacity", 0.8),
        Column("Location", 1.9), Column("Status", 1.0), Column("", None, "right", width=124),
    )

    def __init__(self, dashboard, **kwargs) -> None:
        super().__init__(dashboard, **kwargs)
        bar = toolbar(height=46)
        search = SearchBox(hint="Search rooms...")
        search.on_text = self._filter
        bar.add_widget(search)
        bar.add_widget(Widget())
        add = AppButton(text="Add room", icon_name="plus", variant="primary", width=dp(130))
        add.size_hint_y = 1
        add.bind(on_release=lambda *_: self._open_form())
        bar.add_widget(add)
        self.add(bar)

        self.table = Table(self.COLUMNS, row_height=56, empty_title="No rooms yet",
                           empty_text="Register classrooms and labs so classes can be scheduled.",
                           empty_icon="door")
        self.add(self.table)
        self._search = search
        self._render()

    def _render(self, query: str = "") -> None:
        needle = query.strip().casefold()
        rows = []
        for room in self.service.rooms:
            haystack = f"{room.room_code} {room.room_type} {room.building} {room.floor}".casefold()
            if needle and needle not in haystack:
                continue
            rows.append(self._build_row(room))
        self.table.set_rows(rows)

    def _build_row(self, room: Room):
        type_color, type_bg = ((theme.WARNING, theme.WARNING_SOFT) if room.is_lab
                               else (theme.PRIMARY, theme.PRIMARY_SOFT))
        status_color, status_bg = ((theme.SUCCESS, theme.SUCCESS_SOFT) if room.status == "Active"
                                   else (theme.WARNING, theme.WARNING_SOFT))
        return [
            text(room.room_code, size=theme.SIZE_SM + 1, color=theme.INK, bold=True),
            Badge(room.room_type, fg=type_color, bg=type_bg),
            text(f"{room.capacity} seats", size=theme.SIZE_SM, color=theme.MUTED),
            text(f"{room.building} · {room.floor}", size=theme.SIZE_SM, color=theme.MUTED,
                 shorten=True),
            Badge(room.status, fg=status_color, bg=status_bg),
            row_actions(
                _small_action("Edit", "secondary", 52, lambda: self._open_form(room)),
                _small_action("Delete", "danger", 60, lambda: self._delete(room)),
            ),
        ]

    def _filter(self, query: str) -> None:
        self._render(query)

    def _open_form(self, room: Room | None = None) -> None:
        fields = [
            {"key": "room_code", "label": "Room code", "required": True,
             "placeholder": "e.g. C-204 or LAB-4", "value": room.room_code if room else ""},
            {"key": "room_type", "label": "Type", "type": "select", "required": True,
             "options": [(value, value) for value in config.ROOM_TYPES],
             "value": room.room_type if room else "Classroom"},
            {"key": "capacity", "label": "Capacity", "required": True,
             "placeholder": "40", "value": str(room.capacity) if room else ""},
            {"key": "building", "label": "Building", "required": True,
             "placeholder": "Main Building", "value": room.building if room else ""},
            {"key": "floor", "label": "Floor", "required": True,
             "placeholder": "2nd Floor", "value": room.floor if room else ""},
            {"key": "status", "label": "Status", "type": "select", "required": True,
             "options": [(value, value) for value in config.ROOM_STATES],
             "value": room.status if room else "Active"},
        ]
        FormModal(
            title="Edit room" if room else "Add room",
            subtitle="Rooms marked Maintenance are hidden from scheduling until restored.",
            fields=fields,
            rows=[["room_code", "room_type"], ["capacity"], ["building", "floor"], ["status"]],
            submit_label="Save room",
            height=580,
            danger=("Delete", lambda: self._delete(room)) if room else None,
            on_submit=lambda values: self._save(values, room),
        ).open()

    def _save(self, values: dict[str, str], room: Room | None) -> None:
        self.service.save_room(values, room.room_id if room else None)
        self.notify(f"Room {'updated' if room else 'added'} successfully.")
        self.dashboard.rebuild()

    def _delete(self, room: Room) -> None:
        def run() -> None:
            try:
                self.service.delete_room(room.room_id)
            except Exception as exc:  # noqa: BLE001
                self.notify(str(exc), kind="error", duration=6)
                return
            self.notify(f"Room {room.room_code} deleted.")
            self.dashboard.rebuild()

        self.confirm("Delete room", f"Delete {room.room_code}? Classes booked there will remain unchanged.",
                     run)


# ---------------------------------------------------------------------------- courses
class CoursesPanel(Panel):
    COLUMNS = (
        Column("Code", 0.9), Column("Course title", 3.0), Column("Credit", 0.7),
        Column("Semester", 1.2), Column("Classes", 0.8), Column("", None, "right", width=124),
    )

    def __init__(self, dashboard, **kwargs) -> None:
        super().__init__(dashboard, **kwargs)
        bar = toolbar(height=46)
        search = SearchBox(hint="Search courses...")
        search.on_text = self._render
        bar.add_widget(search)
        bar.add_widget(Widget())
        if self.can("manage_routine"):
            add = AppButton(text="Add course", icon_name="plus", variant="primary",
                            width=dp(134))
            add.size_hint_y = 1
            add.bind(on_release=lambda *_: self._open_form())
            bar.add_widget(add)
        self.add(bar)

        self.table = Table(self.COLUMNS, row_height=54, empty_title="No courses yet",
                           empty_text="Add the courses offered this semester before scheduling classes.",
                           empty_icon="book")
        self.add(self.table)
        self._render()

    def _render(self, query: str = "") -> None:
        needle = query.strip().casefold()
        dept = getattr(self.dashboard, "department_id", None)
        counts: dict[str, int] = {}
        for session in self.service.sessions_for_department(dept):
            counts[session.course_code] = counts.get(session.course_code, 0) + 1
        rows = []
        for course in self.service.courses_for_department(dept):
            haystack = f"{course.course_code} {course.title} {course.semester}".casefold()
            if needle and needle not in haystack:
                continue
            rows.append([
                text(course.course_code, size=theme.SIZE_SM + 0.5, color=theme.INK, bold=True),
                text(course.title, size=theme.SIZE_SM, color=theme.TEXT, shorten=True),
                text(f"{course.credit:g}", size=theme.SIZE_SM, color=theme.MUTED),
                text(course.semester, size=theme.SIZE_SM, color=theme.MUTED),
                Badge(f"{counts.get(course.course_code, 0)} classes", fg=theme.SUCCESS,
                      bg=theme.SUCCESS_SOFT),
                row_actions(
                    _small_action("Edit", "secondary", 52, lambda: self._open_form(course)),
                    _small_action("Delete", "danger", 60, lambda: self._delete(course)),
                ),
            ])
        self.table.set_rows(rows)

    def _open_form(self, course: Course | None = None) -> None:
        fields = [
            {"key": "course_code", "label": "Course code", "required": True,
             "placeholder": "CSE 309", "value": course.course_code if course else ""},
            {"key": "title", "label": "Course title", "required": True,
             "placeholder": "e.g. Artificial Intelligence",
             "value": course.title if course else ""},
            {"key": "credit", "label": "Credit", "required": True, "placeholder": "3",
             "value": f"{course.credit:g}" if course else "3"},
            {"key": "semester", "label": "Semester", "required": True,
             "value": course.semester if course else self.service.semester()},
            {"key": "department_id", "label": "Department", "type": "select",
             "required": True,
             "options": self.service.department_options(active_only=True),
             "value": course.department_id if course else
             (getattr(self.dashboard, "department_id", None) or "D-001")},
        ]
        FormModal(
            title="Edit course" if course else "Add course",
            subtitle="Course codes appear on the routine grid and PDF exports.",
            fields=fields,
            rows=[["course_code", "credit"], ["title"], ["semester", "department_id"]],
            submit_label="Save course",
            height=480,
            danger=("Delete", lambda: self._delete(course)) if course else None,
            on_submit=lambda values: self._save(values, course),
        ).open()

    def _save(self, values: dict[str, str], course: Course | None) -> None:
        self.service.save_course(values, course.course_code if course else None)
        self.notify(f"Course {'updated' if course else 'added'} successfully.")
        self.dashboard.rebuild()

    def _delete(self, course: Course) -> None:
        def run() -> None:
            try:
                self.service.delete_course(course.course_code)
            except Exception as exc:  # noqa: BLE001
                self.notify(str(exc), kind="error", duration=6)
                return
            self.notify(f"{course.course_code} deleted.")
            self.dashboard.rebuild()

        self.confirm("Delete course", f"Delete {course.course_code} · {course.title}?", run)


# --------------------------------------------------------------------------- routine
class RoutinePanel(Panel):
    MODES = (("section", "Section grid"), ("teacher", "By teacher"))

    def __init__(self, dashboard, **kwargs) -> None:
        super().__init__(dashboard, **kwargs)
        self.mode = dashboard.routine_mode
        self.section = dashboard.routine_section
        self.teacher_id = dashboard.routine_teacher or (
            self.service.teachers[0].teacher_id if self.service.teachers else "")

        bar = toolbar(height=44, spacing=10)
        modes = SegmentedControl(options=self.MODES, value=self.mode)
        modes.on_change = self._set_mode
        modes.width = dp(196)
        bar.add_widget(modes)

        if self.mode == "section":
            sections = SegmentedControl(
                options=tuple((("All", "All"),) + tuple((s, s) for s in config.SECTIONS)),
                value=self.section,
            )
            sections.on_change = self._set_section
            sections.width = dp(190)
            bar.add_widget(sections)
        else:
            from ..widgets import CompactSelect

            picker = CompactSelect(
                options=[(t.teacher_id, t.name)
                         for t in self.service.teachers_for_department(
                             getattr(self.dashboard, "department_id", None))],
                value=self.teacher_id, placeholder="Select teacher", min_width=238)
            picker.on_change = self._set_teacher
            bar.add_widget(picker)

        bar.add_widget(Widget())
        if self.can("manage_routine"):
            add = AppButton(text="Add class", icon_name="plus", variant="primary",
                            width=dp(126))
            add.size_hint_y = 1
            add.bind(on_release=lambda *_: self._open_form())
            bar.add_widget(add)
        self.add(bar)

        dept = getattr(self.dashboard, "department_id", None)
        if self.mode == "section":
            sessions = self.service.sessions_for_section(self.section, dept)
            subtitle = ("All sections · " if self.section == "All" else f"Section {self.section} · ") \
                + f"{len(sessions)} classes per week"
        else:
            sessions = [s for s in self.service.sessions_for_teacher(self.teacher_id)
                        if self.service.course_department(s.course_code) == dept
                        or dept is None]
            subtitle = f"{self.service.teacher_name(self.teacher_id)} · {len(sessions)} classes per week"

        grid_card = Card(padding=dp(8), size_hint_y=None, border_color=theme.BORDER)
        grid = Timetable(self.service, sessions, on_session=self._open_form,
                         on_empty=self._add_at, highlight_today=True)
        grid_card.height = grid.height + dp(16)
        grid_card.add_widget(grid)
        self.add(grid_card)

        legend = BoxLayout(size_hint_y=None, height=dp(26), spacing=dp(16), padding=(dp(4), 0))
        for section in config.SECTIONS:
            accent, _ = theme.SECTION_COLORS[section]
            legend.add_widget(legend_chip(accent, f"Section {section}"))
        legend.add_widget(Widget())
        legend.add_widget(text("Click a class to edit · click an empty slot to add",
                               size=theme.SIZE_XS, color=theme.FAINT, halign="right"))
        self.add(legend)
        self.add(text(subtitle, size=theme.SIZE_XS, color=theme.FAINT,
                      size_hint_y=None, height=dp(16), padding=(dp(4), 0)))

    # ------------------------------------------------------------------- state
    def _set_mode(self, mode: str) -> None:
        self.dashboard.routine_mode = mode
        self.dashboard.rebuild()

    def _set_section(self, section: str) -> None:
        self.dashboard.routine_section = section
        self.dashboard.rebuild()

    def _set_teacher(self, teacher_id: str) -> None:
        self.dashboard.routine_teacher = teacher_id
        self.dashboard.rebuild()

    def _add_at(self, day: str, slot_index: int) -> None:
        start, end = config.TIME_SLOTS[slot_index]
        section = self.section if self.section in config.SECTIONS else "A"
        self._open_form(prefill={"day": day, "slot": f"{start}-{end}", "section": section})

    # -------------------------------------------------------------------- form
    def _open_form(self, session: Session | None = None, prefill: dict | None = None) -> None:
        prefill = prefill or {}
        course_value = session.course_code if session else prefill.get("course_code", "")
        if not course_value and self.service.courses:
            course_value = self.service.courses[0].course_code
        teacher_value = session.teacher_id if session else prefill.get(
            "teacher_id", self.teacher_id if self.mode == "teacher" else
            (self.service.teachers[0].teacher_id if self.service.teachers else ""))
        room_value = session.room_id if session else prefill.get(
            "room_id", (self.service.room_options(active_only=True) or [("", "")])[0][0])
        slot_value = f"{session.start_time}-{session.end_time}" if session else prefill.get("slot", "")
        section_value = session.section if session else prefill.get("section", "A")
        day_value = session.day if session else prefill.get("day", config.DAYS[0])

        dept = getattr(self.dashboard, "department_id", None)
        dept_courses = {c.course_code for c in self.service.courses_for_department(dept)}
        teacher_opts = [(t.teacher_id, t.name)
                        for t in self.service.teachers_for_department(dept)]
        fields = [
            {"key": "course_code", "label": "Course", "type": "select", "required": True,
             "options": [o for o in self.service.course_options()
                         if o[0] in dept_courses or dept is None], "value": course_value},
            {"key": "section", "label": "Section", "type": "select", "required": True,
             "options": [(value, f"Section {value}") for value in config.SECTIONS],
             "value": section_value},
            {"key": "teacher_id", "label": "Teacher", "type": "select", "required": True,
             "options": teacher_opts or self.service.teacher_options(), "value": teacher_value},
            {"key": "room_id", "label": "Room", "type": "select", "required": True,
             "options": self.service.room_options(active_only=True), "value": room_value},
            {"key": "day", "label": "Day", "type": "select", "required": True,
             "options": [(day, day) for day in config.DAYS], "value": day_value},
            {"key": "slot", "label": "Time slot", "type": "select", "required": True,
             "options": [(f"{start}-{end}", f"{format_time(start)} - {format_time(end)}")
                         for start, end in config.TIME_SLOTS],
             "value": slot_value, "hint": "Slots are 90 minutes, Sunday to Friday."},
            {"key": "semester", "label": "Semester", "required": True,
             "value": session.semester if session else self.service.semester()},
        ]
        FormModal(
            title="Edit class" if session else "Schedule a class",
            subtitle="Conflicts with a teacher or room are blocked automatically.",
            fields=fields,
            rows=[["course_code"], ["section", "teacher_id"], ["room_id", "slot"],
                  ["day", "semester"]],
            submit_label="Save class",
            height=580,
            danger=("Delete", lambda: self._delete(session)) if session else None,
            on_submit=lambda values: self._save(values, session),
        ).open()

    def _save(self, values: dict[str, str], session: Session | None) -> None:
        self.service.save_session(values, session.session_id if session else None)
        self.dashboard.routine_mode = self.mode
        self.notify(f"Class {'updated' if session else 'scheduled'} successfully.")
        self.dashboard.rebuild()

    def _delete(self, session: Session) -> None:
        def run() -> None:
            try:
                self.service.delete_session(session.session_id)
            except Exception as exc:  # noqa: BLE001
                self.notify(str(exc), kind="error", duration=6)
                return
            self.notify("Class removed from the routine.")
            self.dashboard.rebuild()

        self.confirm(
            "Delete class",
            f"Remove {session.course_code} (Section {session.section}) on {session.day} "
            f"{format_time(session.start_time)}?",
            run,
        )


# ------------------------------------------------------------------------ room status
class RoomStatusPanel(Panel):
    def __init__(self, dashboard, **kwargs) -> None:
        super().__init__(dashboard, **kwargs)
        self._minute = ""

        card = Card(orientation="vertical", padding=dp(18), spacing=dp(4),
                    size_hint_y=None, height=dp(96))
        top = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(8))
        top.add_widget(text("Live room availability", size=theme.SIZE_LG, color=theme.INK, bold=True))
        top.add_widget(Widget())
        top.add_widget(Widget())
        top.add_widget(LiveDot(color=theme.SUCCESS))
        top.add_widget(text("Live", size=theme.SIZE_XS, color=theme.SUCCESS, bold=True,
                            size_hint_x=None, width=dp(26)))
        refresh = AppButton(text="Refresh", icon_name="refresh", variant="secondary", small=True,
                            width=dp(98), height=dp(32))
        refresh.bind(on_release=lambda *_: self._rebuild_cards(force=True))
        top.add_widget(refresh)
        card.add_widget(top)
        self._stamp = text("", size=theme.SIZE_XS, color=theme.FAINT)
        card.add_widget(self._stamp)
        card.add_widget(text("Occupied rooms show the class in progress right now. "
                             "Yellow rooms are out of service.",
                             size=theme.SIZE_XS, color=theme.FAINT))
        self.add(card)

        self._grid_host = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(14))
        self._grid_host.bind(minimum_height=self._grid_host.setter("height"))
        self.add(self._grid_host)
        self._rebuild_cards(force=True)

    def _rebuild_cards(self, force: bool = False) -> None:
        context = self.service.time_context()
        minute = context["now"].strftime("%Y-%m-%d %H:%M")
        if not force and minute == self._minute:
            return
        self._minute = minute
        self._stamp.text = f"Updated {context['stamp']} · auto-refreshes every 30 seconds"

        self._grid_host.clear_widgets()
        statuses = self.service.room_statuses()
        statuses.sort(key=lambda item: (item.state == "Available", item.room.room_code))
        row: BoxLayout | None = None
        for index, status in enumerate(statuses):
            if index % 3 == 0:
                row = BoxLayout(size_hint_y=None, height=dp(176), spacing=dp(14))
                self._grid_host.add_widget(row)
            card = self._room_card(status)
            card.size_hint_x = 1
            row.add_widget(card)
        if row is not None and len(statuses) % 3:
            for _ in range(3 - len(statuses) % 3):
                row.add_widget(Widget())

    def _room_card(self, status) -> Card:
        room = status.room
        card = Card(orientation="vertical", padding=dp(14), spacing=dp(4),
                    size_hint_y=None, height=dp(176))
        top = BoxLayout(size_hint_y=None, height=dp(26), spacing=dp(8))
        top.add_widget(text(room.room_code, size=theme.SIZE_LG - 1, color=theme.INK, bold=True))
        type_color, type_bg = ((theme.WARNING, theme.WARNING_SOFT) if room.is_lab
                               else (theme.PRIMARY, theme.PRIMARY_SOFT))
        top.add_widget(Badge(room.room_type, fg=type_color, bg=type_bg))
        top.add_widget(Widget())
        color, bg = {
            "Occupied": (theme.DANGER, theme.DANGER_SOFT),
            "Available": (theme.SUCCESS, theme.SUCCESS_SOFT),
            "Maintenance": (theme.WARNING, theme.WARNING_SOFT),
        }[status.state]
        top.add_widget(Badge(status.state, fg=color, bg=bg))
        card.add_widget(top)

        card.add_widget(text(f"{room.building} · {room.floor} · {room.capacity} seats",
                             size=theme.SIZE_XS, color=theme.MUTED, shorten=True))
        card.add_widget(Divider())
        card.add_widget(VSpace(2))

        if status.current is not None:
            line1 = f"Now · {status.current.course_code} ({status.current.section})"
            line2 = (f"{format_time(status.current.start_time)} - "
                     f"{format_time(status.current.end_time)} · "
                     f"{self.service.teacher_name(status.current.teacher_id)}")
        elif status.state == "Maintenance":
            line1 = "Out of service"
            line2 = "Restore the room from Rooms to schedule classes"
        else:
            line1 = "Available now"
            line2 = status.next_label
        card.add_widget(text(line1, size=theme.SIZE_SM, color=theme.INK, bold=True, shorten=True))
        card.add_widget(text(line2, size=theme.SIZE_XS, color=theme.MUTED, shorten=True))
        card.add_widget(Widget())

        today = [s for s in self.service.sessions_for_room(room.room_id)
                 if s.day == date.today().strftime("%A")]
        card.add_widget(SlotBar(today, self.service))
        count = status.classes_today
        card.add_widget(text(f"{count} class{'es' if count != 1 else ''} today · 6 slots",
                             size=9.5, color=theme.FAINT, size_hint_y=None, height=dp(14)))
        return card

    def on_tick(self) -> None:
        self._rebuild_cards()
