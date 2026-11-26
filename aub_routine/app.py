"""Kivy application object and entry point wiring."""

from __future__ import annotations

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.screenmanager import ScreenManager, SlideTransition

from . import config
from .models import User
from .services import RoutineService, ValidationError
from .storage import DataStore, StorageError
from .ui import theme
from .ui.auth import LoginScreen, SetupScreen
from .ui.modals import FormModal
from .ui.panels.admin import DepartmentsPanel, RolesPanel, UsersPanel
from .ui.screens import (AdminScreen, CoordinatorScreen, StudentScreen,
                         TeacherScreen)
from .ui.widgets import ToastLayer


class AUBRoutineApp(App):
    """Desktop application controller."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.current_user: User | None = None

    def build(self) -> FloatLayout:
        theme.register_fonts()
        theme.load_saved_mode()
        Window.clearcolor = theme.rgba(theme.BG)
        self.title = f"{config.APP_NAME} · {config.UNIVERSITY}"
        self._set_window_icon()

        self.store = DataStore()
        self._load_issues = self.store.load()
        self.service = RoutineService(self.store)

        self.root_layer = FloatLayout()
        self.sm = ScreenManager(transition=SlideTransition(direction="left", duration=0.22))
        self.setup_screen = SetupScreen(self)
        self.login_screen = LoginScreen(self)
        self.sm.add_widget(self.setup_screen)
        self.sm.add_widget(self.login_screen)

        self.coordinator = CoordinatorScreen(self)
        self.teacher = TeacherScreen(self)
        self.student = StudentScreen(self)
        self.admin = AdminScreen(self)
        for screen in (self.coordinator, self.teacher, self.student, self.admin):
            self.sm.add_widget(screen)

        self.toasts = ToastLayer()
        self.root_layer.add_widget(self.sm)
        self.root_layer.add_widget(self.toasts)
        Clock.schedule_once(self._after_start, 0.5)
        return self.root_layer

    @staticmethod
    def _set_window_icon() -> None:
        icon = config.resource_path("assets", "icon.png")
        if not icon.exists():
            return
        try:
            Window.set_icon(str(icon))
        except Exception:  # pragma: no cover - platform specific
            pass

    # ------------------------------------------------------------------ lifecycle
    def _after_start(self, _dt: float) -> None:
        if self.service.needs_setup():
            self.sm.current = "setup"
            return
        self.sm.current = "login"
        if self.store.seeded:
            self.notify("Sample routine loaded — sign in to continue.",
                        kind="info", duration=5)
        elif self._load_issues:
            self.notify(f"Loaded with {len(self._load_issues)} data issue(s).",
                        kind="warning", duration=8)

    def on_stop(self) -> None:
        try:
            self.store.save_all()
        except StorageError:  # pragma: no cover - nothing useful to do on exit
            pass

    # -------------------------------------------------------------------- auth
    def login(self, user: User) -> None:
        self.current_user = user
        self.service.actor = user
        self._enter_dashboard(user)

    def logout(self) -> None:
        self.current_user = None
        self.service.actor = None
        self.sm.current = "login"

    def _enter_dashboard(self, user: User) -> None:
        role = self.service.role(user.role_id)
        dashboard = role.base_dashboard if role else "student"
        screen = {
            "coordinator": self.coordinator,
            "teacher": self.teacher,
            "student": self.student,
            "admin": self.admin,
        }.get(dashboard, self.student)
        if dashboard == "teacher" and user.teacher_id:
            self.teacher.teacher_id = user.teacher_id
        if dashboard in ("coordinator", "student") and user.department_id:
            setattr(screen, "department_id", user.department_id)
        screen.rebuild()
        self.sm.current = screen.name

    def change_password(self) -> None:
        user = self.current_user
        if user is None:
            return

        FormModal(
            title="Change password",
            fields=[
                {"key": "current_password", "label": "Current password",
                 "required": True},
                {"key": "new_password", "label": "New password", "required": True,
                 "hint": "Min. 10 chars with a letter and a digit."},
                {"key": "confirm_password", "label": "Confirm new password",
                 "required": True},
            ],
            rows=[["current_password"], ["new_password"], ["confirm_password"]],
            submit_label="Change password",
            height=460,
            on_submit=self._submit_change_password,
        ).open()

    def _submit_change_password(self, values: dict[str, str]) -> None:
        user = self.current_user
        if user is None:
            return
        if values.get("new_password") != values.get("confirm_password"):
            raise ValidationError("Passwords do not match.", "confirm_password")
        self.service.change_password(
            user, values.get("current_password", ""), values.get("new_password", ""))
        self.notify("Password changed.")

    # -------------------------------------------------------------------- theme
    def cycle_theme(self) -> None:
        """Single-button theme switch: light → dark → system → light."""
        theme.cycle_mode()
        Window.clearcolor = theme.rgba(theme.BG)
        for screen in (self.login_screen, self.setup_screen, self.coordinator,
                       self.teacher, self.student, self.admin):
            apply = getattr(screen, "apply_theme", None)
            if apply is not None:
                apply()
        self.notify(f"Theme: {theme.mode_label()}", kind="info", duration=2.5)

    # ------------------------------------------------------------------ navigation
    @property
    def dashboard(self):
        screen = self.sm.current_screen
        return screen if isinstance(
            screen, (CoordinatorScreen, TeacherScreen, StudentScreen, AdminScreen)
        ) else None

    def show_dashboard(self, role: str) -> None:
        screen = {"coordinator": self.coordinator, "teacher": self.teacher,
                  "student": self.student, "admin": self.admin}.get(role)
        if screen is None:
            return
        screen.rebuild()
        self.sm.current = screen.name

    # ------------------------------------------------------------------ utilities
    def notify(self, message: str, *, kind: str = "success", action_label: str = "",
               action=None, duration: float = 4.5) -> None:
        self.toasts.notify(message, kind=kind, action_label=action_label, action=action,
                           duration=duration)

    def reload_data(self) -> None:
        try:
            issues = self.store.load()
        except (StorageError, OSError) as exc:
            self.notify(f"Could not reload CSV data: {exc}", kind="error", duration=8)
            return
        self.service.refresh()
        screen = self.dashboard
        if screen is not None:
            screen.rebuild()
        if issues:
            self.notify(f"Reloaded from CSV · {len(issues)} issue(s) reported.",
                        kind="warning", duration=6)
        else:
            self.notify("Reloaded all CSV files successfully.", kind="info")
