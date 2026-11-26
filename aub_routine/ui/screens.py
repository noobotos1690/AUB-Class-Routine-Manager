"""Role selection screen and the three dashboard shells."""

from __future__ import annotations

from typing import Callable

from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.widget import Widget

from .. import config
from ..pdf_export import build_all, build_class_routine, build_test_routine, open_in_explorer
from . import theme
from .icons import Icon
from .panels.admin import DepartmentsPanel, RolesPanel, UsersPanel
from .panels.base import Panel
from .panels.coordinator import (CoursesPanel, OverviewPanel, RoomStatusPanel, RoomsPanel,
                                 RoutinePanel, TeachersPanel)
from .panels.student import StudentRoutinePanel, StudentTestsPanel
from .panels.teacher import AllTestsPanel, ClassTestsPanel, MySchedulePanel
from .widgets import (AppButton, Badge, BrandMark, Card, CompactSelect, PageHeader, Sidebar,
                      VSpace, WrapLabel, hx, text)


class WelcomeCard(Card):
    def __init__(self, *, role: str, title: str, description: str,
                 features: list[str], accent: str, accent_bg: str, icon: str,
                 on_open: Callable[[], None], **kwargs) -> None:
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("padding", dp(22))
        kwargs.setdefault("spacing", dp(6))
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(352))
        super().__init__(**kwargs)

        tile = BoxLayout(size_hint=(None, None), size=(dp(46), dp(46)), padding=dp(11))
        with tile.canvas.before:
            Color(*hx(accent_bg))
            tile_rect = RoundedRectangle(radius=[dp(12)])
        tile.bind(pos=lambda inst, _v: setattr(tile_rect, "pos", inst.pos),
                  size=lambda inst, _v: setattr(tile_rect, "size", inst.size))
        tile_rect.pos, tile_rect.size = tile.pos, tile.size
        tile.add_widget(Icon(name=icon, color=hx(accent), stroke=2.1))
        self.add_widget(tile)

        self.add_widget(text(role.upper(), size=dp(9.5), color=accent, bold=True,
                             size_hint_y=None, height=dp(18)))
        self.add_widget(text(title, size=theme.SIZE_XL, color=theme.INK, bold=True,
                             size_hint_y=None, height=dp(30)))
        description_label = WrapLabel(text=description, font_size=dp(theme.SIZE_SM),
                                      color=hx(theme.MUTED))
        description_label.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
        description_label.height = dp(56)
        self.add_widget(description_label)

        for feature in features:
            row = BoxLayout(size_hint_y=None, height=dp(24), spacing=dp(8))
            icon = Icon(name="check", size_hint=(None, None), size=(dp(13), dp(13)),
                        color=hx(accent), stroke=2.6)
            row.add_widget(icon)
            row.add_widget(text(feature, size=theme.SIZE_SM, color=theme.TEXT, shorten=True))
            self.add_widget(row)

        self.add_widget(Widget())
        button = AppButton(text="Open dashboard", variant="primary", width=dp(160))
        button.size_hint_x = 1
        button.height = dp(42)
        button.size_hint_y = None
        if role == "Coordinator":
            button.variant = "primary"
        elif role == "Teacher":
            button.variant = "secondary"
        else:
            button.variant = "secondary"
        button.bind(on_release=lambda *_: on_open())
        self.add_widget(button)


class WelcomeScreen(Screen):
    def __init__(self, app, **kwargs) -> None:
        kwargs.setdefault("name", "welcome")
        super().__init__(**kwargs)
        self.app = app

        root = FloatLayout()
        self.add_widget(root)

        backdrop = Widget()
        with backdrop.canvas.before:
            Color(*hx(theme.NAVY))
            bg_rect = Rectangle()
            Color(*hx(theme.PRIMARY, 0.16))
            glow_one = Ellipse()
            Color(*hx(theme.SUCCESS, 0.10))
            glow_two = Ellipse()

        def _layout_backdrop(*_args) -> None:
            bg_rect.pos = backdrop.pos
            bg_rect.size = backdrop.size
            glow_one.pos = (backdrop.width * 0.55, backdrop.height * 0.58)
            glow_one.size = (backdrop.width * 0.6, backdrop.width * 0.6)
            glow_two.pos = (-backdrop.width * 0.15, -backdrop.width * 0.2)
            glow_two.size = (backdrop.width * 0.45, backdrop.width * 0.45)

        backdrop.bind(pos=_layout_backdrop, size=_layout_backdrop)
        root.add_widget(backdrop)
        _layout_backdrop()

        content = BoxLayout(orientation="vertical", padding=(dp(56), dp(34), dp(56), dp(26)),
                            spacing=dp(18))
        root.add_widget(content)

        # ------------------------------------------------------------------ header
        top = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(12))
        top.add_widget(BrandMark(46))
        titles = BoxLayout(orientation="vertical", spacing=0)
        titles.add_widget(text(config.UNIVERSITY, size=theme.SIZE_MD, color=theme.WHITE, bold=True))
        titles.add_widget(text(config.DEPARTMENT, size=theme.SIZE_XS, color=theme.ON_DARK_MUTED))
        top.add_widget(titles)
        top.add_widget(Widget())
        top.add_widget(Badge(f"{config.DEFAULT_SEMESTER} · CSE", fg=theme.WHITE,
                             bg=theme.NAVY_RAISED, pad_x=12, pad_y=5))
        top.add_widget(Badge(f"v{config.APP_VERSION}", fg=theme.ON_DARK_MUTED, bg=theme.NAVY_RAISED,
                             pad_x=10, pad_y=5))
        content.add_widget(top)

        content.add_widget(VSpace(22))

        headline = text("One routine. Three clear views.", size=dp(33), color=theme.WHITE,
                        bold=True, size_hint_y=None, height=dp(46))
        content.add_widget(headline)

        subtitle_row = BoxLayout(size_hint_y=None, spacing=dp(0))
        subtitle = WrapLabel(
            text="Plan the CSE timetable, publish class tests and hand students a print-ready "
                 "routine — all stored locally in plain CSV files.",
            font_size=dp(theme.SIZE_MD),
            color=hx("#CBD5E1"),
        )
        subtitle.bind(width=lambda inst, width: setattr(inst, "text_size", (width, None)))
        subtitle_row.add_widget(subtitle)
        subtitle_row.add_widget(Widget(size_hint_x=0.55))
        subtitle_row.height = dp(48)
        content.add_widget(subtitle_row)

        content.add_widget(VSpace(14))

        # ------------------------------------------------------------------- cards
        cards = BoxLayout(size_hint_y=None, height=dp(352), spacing=dp(18))
        cards.add_widget(WelcomeCard(
            role="Coordinator",
            title="Course Coordinator",
            description="Own the weekly grid: manage faculty and rooms, then schedule classes with "
                        "conflict checking built in.",
            features=["Teachers, rooms and courses", "Drag-free weekly scheduling",
                      "Live room availability"],
            accent=theme.PRIMARY,
            accent_bg=theme.PRIMARY_SOFT,
            icon="grid",
            on_open=lambda: app.show_dashboard("coordinator"),
        ))
        cards.add_widget(WelcomeCard(
            role="Teacher",
            title="Teacher",
            description="See your teaching week at a glance and schedule class tests for the "
                        "sections you handle.",
            features=["Your personal timetable", "Add class tests in seconds",
                      "Consolidated test routine"],
            accent=theme.SUCCESS,
            accent_bg=theme.SUCCESS_SOFT,
            icon="book",
            on_open=lambda: app.show_dashboard("teacher"),
        ))
        cards.add_widget(WelcomeCard(
            role="Student",
            title="Student",
            description="Check the class and test routine for your section, then download a clean "
                        "PDF for the noticeboard.",
            features=["Weekly class routine", "Upcoming test schedule",
                      "Download formatted PDFs"],
            accent=theme.WARNING,
            accent_bg=theme.WARNING_SOFT,
            icon="download",
            on_open=lambda: app.show_dashboard("student"),
        ))
        content.add_widget(cards)

        content.add_widget(Widget())
        footer = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(10))
        footer.add_widget(text(f"Data folder: {config.data_dir()}", size=theme.SIZE_XS,
                               color=theme.ON_DARK_MUTED, shorten=True))
        footer.add_widget(Widget())
        footer.add_widget(text("Exports: PDF · A4", size=theme.SIZE_XS, color=theme.ON_DARK_MUTED,
                               halign="right"))
        content.add_widget(footer)


# --------------------------------------------------------------------------- dashboards
class DashboardScreen(Screen):
    ROLE_TITLE = ""
    SCREEN_NAME = ""
    NAV: list[dict] = []
    NAV_PERMISSIONS: dict[str, str] = {}  # nav key -> required permission
    PANELS: dict[str, type[Panel]] = {}

    def __init__(self, app, **kwargs) -> None:
        kwargs.setdefault("name", self.SCREEN_NAME)
        super().__init__(**kwargs)
        self.app = app
        self.service = app.service
        self.department_id = getattr(app.current_user, "department_id", "") or None
        self.current_key: str | None = None
        self.panel: Panel | None = None
        self._first_key = ""
        self._ticker = Clock.schedule_interval(self._tick, 30)
        self._build()

    def _build(self) -> None:
        self.clear_widgets()
        root = BoxLayout()
        self.add_widget(root)

        nav_items = [
            (item["key"], item["label"], item["icon"]) for item in self.NAV
            if self.can(self.NAV_PERMISSIONS.get(item["key"], "view_routine"))
        ]
        if not nav_items:
            nav_items = [(self.NAV[0]["key"], self.NAV[0]["label"], self.NAV[0]["icon"])]
        self._first_key = nav_items[0][0]
        self.sidebar = Sidebar(
            brand="AUB Routine",
            role=self.ROLE_TITLE,
            items=nav_items,
            on_select=self.show,
        )
        root.add_widget(self.sidebar)

        main = BoxLayout(orientation="vertical")
        first = next(item for item in self.NAV if item["key"] == self._first_key)
        self.header = PageHeader(first["title"], first["subtitle"])
        main.add_widget(self.header)
        self.body = BoxLayout()
        main.add_widget(self.body)
        root.add_widget(main)

        self._install_footer()
        self.show(self.current_key or self._first_key)

    def apply_theme(self) -> None:
        """Rebuild every widget so the new palette is picked up."""
        key = self.current_key
        self._build()
        if key:
            self.show(key)

    def can(self, permission: str) -> bool:
        return self.service.can(getattr(self.app, "current_user", None), permission)

    # ------------------------------------------------------------------- footer
    def _install_footer(self) -> None:
        footer = self.sidebar.footer
        footer.clear_widgets()
        footer.height = dp(96)

        user = getattr(self.app, "current_user", None)
        who = user.username if user else ""
        role_name = ""
        if user is not None:
            role = self.service.role(user.role_id)
            role_name = role.name if role else ""
        footer.add_widget(text(f"{who} · {role_name}", size=theme.SIZE_XS,
                               color=theme.ON_DARK_MUTED, halign="left",
                               size_hint_y=None, height=dp(16)))

        actions = BoxLayout(size_hint_y=None, height=dp(32), spacing=dp(6))
        theme_button = AppButton(text=f"Theme: {theme.mode_label()}",
                                 icon_name="grid", variant="inverse",
                                 small=True, width=dp(118), height=dp(32))
        theme_button.size_hint_y = None
        theme_button.bind(on_release=lambda *_: self.app.cycle_theme())
        actions.add_widget(theme_button)
        pw_button = AppButton(text="Password", icon_name="switch", variant="inverse",
                              small=True, width=dp(96), height=dp(32))
        pw_button.size_hint_y = None
        pw_button.bind(on_release=lambda *_: self.app.change_password())
        actions.add_widget(pw_button)
        logout_button = AppButton(text="Log out", icon_name="close", variant="inverse",
                                  small=True, width=dp(96), height=dp(32))
        logout_button.size_hint_y = None
        logout_button.bind(on_release=lambda *_: self.app.logout())
        actions.add_widget(logout_button)
        footer.add_widget(actions)

        footer.add_widget(self.sidebar._footer_note)
        self.sidebar.set_footer_note(f"CSV database · {config.data_dir().name}/")

    # --------------------------------------------------------------------- nav
    def show(self, key: str) -> None:
        if key not in self.PANELS:
            return
        spec = next(item for item in self.NAV if item["key"] == key)
        self.current_key = key
        self.sidebar.set_active(key)
        self.header.set_title(spec["title"], spec["subtitle"])
        self.header.set_actions(self._header_actions(key))
        self.body.clear_widgets()
        panel = self.PANELS[key](self)
        self.panel = panel
        self.body.add_widget(panel)

    def rebuild(self) -> None:
        if self.current_key:
            self.show(self.current_key)

    def _tick(self, _dt: float) -> None:
        if self.panel is not None:
            self.panel.on_tick()

    def _header_actions(self, key: str) -> list[Widget]:
        return []


class CoordinatorScreen(DashboardScreen):
    ROLE_TITLE = "Course coordinator"
    SCREEN_NAME = "coordinator"
    NAV_PERMISSIONS = {key: "manage_routine" for key in (
        "teachers", "rooms", "courses", "routine", "rooms_status")}
    NAV = [
        {"key": "overview", "label": "Overview", "icon": "grid",
         "title": "Coordinator dashboard", "subtitle": "Fall 2026 · Department of CSE"},
        {"key": "teachers", "label": "Teachers", "icon": "users",
         "title": "Teachers", "subtitle": "Faculty profiles, contact details and weekly load"},
        {"key": "rooms", "label": "Rooms & labs", "icon": "door",
         "title": "Rooms & labs", "subtitle": "Classrooms, labs, capacity and service status"},
        {"key": "courses", "label": "Courses", "icon": "book",
         "title": "Courses", "subtitle": "Courses offered by the department this semester"},
        {"key": "routine", "label": "Weekly routine", "icon": "calendar",
         "title": "Weekly class routine", "subtitle": "Schedule classes and resolve clashes"},
        {"key": "rooms_status", "label": "Room status", "icon": "activity",
         "title": "Room status", "subtitle": "Live availability of every classroom and lab"},
    ]
    PANELS = {
        "overview": OverviewPanel,
        "teachers": TeachersPanel,
        "rooms": RoomsPanel,
        "courses": CoursesPanel,
        "routine": RoutinePanel,
        "rooms_status": RoomStatusPanel,
    }

    def __init__(self, app, **kwargs) -> None:
        self.routine_mode = "section"
        self.routine_section = "All"
        self.routine_teacher = ""
        super().__init__(app, **kwargs)

    def _header_actions(self, key: str) -> list[Widget]:
        semester = Badge(self.service.semester(), fg=theme.MUTED, bg=theme.SURFACE_ALT)
        return [semester]


class TeacherScreen(DashboardScreen):
    ROLE_TITLE = "Teacher"
    SCREEN_NAME = "teacher"
    NAV_PERMISSIONS = {"tests": "manage_routine"}
    NAV = [
        {"key": "schedule", "label": "My schedule", "icon": "calendar",
         "title": "My schedule", "subtitle": "Your teaching week and room allocations"},
        {"key": "tests", "label": "Class tests", "icon": "book",
         "title": "Class tests", "subtitle": "Schedule tests for the courses you teach"},
        {"key": "test_routine", "label": "Test routine", "icon": "file",
         "title": "Test routine", "subtitle": "Consolidated test schedule across all courses"},
    ]
    PANELS = {
        "schedule": MySchedulePanel,
        "tests": ClassTestsPanel,
        "test_routine": AllTestsPanel,
    }

    def __init__(self, app, **kwargs) -> None:
        user = getattr(app, "current_user", None)
        teachers = app.service.teachers
        self.teacher_id = (
            user.teacher_id if user and user.teacher_id
            else (teachers[0].teacher_id if teachers else "")
        )
        super().__init__(app, **kwargs)

    def set_teacher(self, teacher_id: str) -> None:
        self.teacher_id = teacher_id
        self.rebuild()

    def _header_actions(self, key: str) -> list[Widget]:
        wrapper = BoxLayout(size_hint=(None, 1), spacing=dp(8))
        label = text("Viewing as", size=theme.SIZE_XS, color=theme.FAINT,
                     size_hint=(None, 1), width=dp(62))
        wrapper.add_widget(label)
        selector = CompactSelect(
            options=self.service.teacher_options(),
            value=self.teacher_id,
            placeholder="Select teacher",
            min_width=246,
        )
        selector.on_change = self.set_teacher
        wrapper.add_widget(selector)
        wrapper.width = dp(62 + 8 + 246)
        return [wrapper]


class StudentScreen(DashboardScreen):
    ROLE_TITLE = "Student"
    SCREEN_NAME = "student"
    NAV = [
        {"key": "routine", "label": "Class routine", "icon": "calendar",
         "title": "Class routine", "subtitle": "Your weekly CSE timetable, published by the department"},
        {"key": "tests", "label": "Test routine", "icon": "book",
         "title": "Test routine", "subtitle": "Every class test scheduled this semester"},
    ]
    PANELS = {
        "routine": StudentRoutinePanel,
        "tests": StudentTestsPanel,
    }

    def __init__(self, app, **kwargs) -> None:
        self.section = "All"
        super().__init__(app, **kwargs)

    def set_section(self, value: str) -> None:
        self.section = value
        self.rebuild()

    def _header_actions(self, key: str) -> list[Widget]:
        wrapper = BoxLayout(size_hint=(None, 1), spacing=dp(8))
        wrapper.add_widget(CompactSelect(
            options=[("All", "All sections")]
                    + [(s, f"Section {s}") for s in config.SECTIONS],
            value=self.section,
            placeholder="Section",
            min_width=134,
            on_change=self.set_section,
        ))
        class_pdf = AppButton(text="Class PDF", icon_name="download", variant="secondary",
                              width=dp(122), height=dp(38))
        class_pdf.bind(on_release=lambda *_: self.export("class"))
        wrapper.add_widget(class_pdf)
        test_pdf = AppButton(text="Test PDF", icon_name="download", variant="primary",
                             width=dp(118), height=dp(38))
        test_pdf.bind(on_release=lambda *_: self.export("test"))
        wrapper.add_widget(test_pdf)
        both = AppButton(text="Both", variant="secondary", width=dp(70), height=dp(38))
        both.bind(on_release=lambda *_: self.export("both"))
        wrapper.add_widget(both)
        wrapper.width = dp(120 + 122 + 118 + 70 + 24)
        return [wrapper] if self.can("export_pdf") else []

    # -------------------------------------------------------------------- export
    def export(self, kind: str) -> None:
        try:
            dept = getattr(self, "department_id", None)
            if kind == "class":
                result = build_class_routine(self.service, section=self.section,
                                             department_id=dept)
                message = f"Class routine PDF saved · {result.filename}"
                target = result.path
            elif kind == "test":
                result = build_test_routine(self.service, section=self.section,
                                            department_id=dept)
                message = f"Test routine PDF saved · {result.filename}"
                target = result.path
            else:
                results = build_all(self.service, section=self.section,
                                    department_id=dept)
                message = f"2 PDFs saved to {results[0].path.parent.name}/"
                target = results[0].path.parent
        except Exception as exc:  # noqa: BLE001 - report, never crash the UI
            self.app.notify(f"PDF export failed: {exc}", kind="error", duration=8)
            return
        self.app.notify(message, kind="success", action_label="Open",
                        action=lambda: open_in_explorer(target), duration=9)


class AdminScreen(DashboardScreen):
    ROLE_TITLE = "Administrator"
    SCREEN_NAME = "admin"
    NAV_PERMISSIONS = {
        "users": "manage_users",
        "roles": "manage_roles",
        "departments": "manage_departments",
    }
    NAV = [
        {"key": "users", "label": "Users", "icon": "users",
         "title": "User management", "subtitle": "Accounts, roles and password resets"},
        {"key": "roles", "label": "Roles", "icon": "grid",
         "title": "Roles & permissions", "subtitle": "Custom roles built on dashboard shells"},
        {"key": "departments", "label": "Departments", "icon": "door",
         "title": "Departments", "subtitle": "Academic units that scope routines and exports"},
    ]
    PANELS = {
        "users": UsersPanel,
        "roles": RolesPanel,
        "departments": DepartmentsPanel,
    }
