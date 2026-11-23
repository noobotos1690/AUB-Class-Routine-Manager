"""Kivy application object and entry point wiring."""

from __future__ import annotations

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.screenmanager import ScreenManager, SlideTransition

from . import config
from .services import RoutineService
from .storage import DataStore, StorageError
from .ui import theme
from .ui.screens import CoordinatorScreen, StudentScreen, TeacherScreen, WelcomeScreen
from .ui.widgets import ToastLayer


class AUBRoutineApp(App):
    """Desktop application controller."""

    def build(self) -> FloatLayout:
        theme.register_fonts()
        Window.clearcolor = theme.rgba(theme.BG)
        self.title = f"{config.APP_NAME} · {config.UNIVERSITY}"
        self._set_window_icon()

        self.store = DataStore()
        self._load_issues = self.store.load()
        self.service = RoutineService(self.store)

        self.root_layer = FloatLayout()
        self.sm = ScreenManager(transition=SlideTransition(direction="left", duration=0.22))
        self.sm.add_widget(WelcomeScreen(self))
        self.coordinator = CoordinatorScreen(self)
        self.teacher = TeacherScreen(self)
        self.student = StudentScreen(self)
        for screen in (self.coordinator, self.teacher, self.student):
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
        if self.store.seeded:
            self.notify("Sample Fall 2026 routine loaded — edit or replace it from the coordinator dashboard.",
                        kind="info", duration=7)
        elif self._load_issues:
            self.notify(f"Loaded with {len(self._load_issues)} data issue(s). Check the CSV files.",
                        kind="warning", duration=8)

    def on_stop(self) -> None:
        try:
            self.store.save_all()
        except StorageError:  # pragma: no cover - nothing useful to do on exit
            pass

    # ------------------------------------------------------------------ navigation
    @property
    def dashboard(self):
        screen = self.sm.current_screen
        return screen if isinstance(screen, (CoordinatorScreen, TeacherScreen, StudentScreen)) else None

    def show_dashboard(self, role: str) -> None:
        screen = {"coordinator": self.coordinator, "teacher": self.teacher,
                  "student": self.student}.get(role)
        if screen is None:
            return
        screen.rebuild()
        self.sm.current = screen.name

    def show_welcome(self) -> None:
        self.sm.current = "welcome"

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
            self.notify(f"Reloaded from CSV · {len(issues)} issue(s) reported.", kind="warning",
                        duration=6)
        else:
            self.notify("Reloaded all five CSV files successfully.", kind="info")
