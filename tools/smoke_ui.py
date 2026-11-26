"""Drive the real app through every screen and save framebuffer screenshots.

Run with:  .venv\\Scripts\\python.exe tools/smoke_ui.py
Screenshots land in ``_shots/``; the app exits automatically.
"""

from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from main import configure_kivy  # noqa: E402

configure_kivy()

from kivy.clock import Clock  # noqa: E402
from kivy.core.window import Window  # noqa: E402
from kivy.uix.screenmanager import NoTransition  # noqa: E402

from aub_routine.app import AUBRoutineApp  # noqa: E402
from aub_routine.services import RoutineService  # noqa: E402
from aub_routine.storage import DataStore  # noqa: E402
from aub_routine import config  # noqa: E402

# Pre-seed a throwaway admin in the smoke data dir, then log in like a user.
_smoke_store = DataStore(config.data_dir())
_smoke_store.load()
_smoke_svc = RoutineService(_smoke_store)
if _smoke_svc.needs_setup():
    _smoke_svc.setup_admin("admin", "ZebraPass123")
    _smoke_store.save_all()

SHOTS = ROOT / "_shots"
SHOTS.mkdir(exist_ok=True)
for old in SHOTS.glob("*.png"):
    old.unlink()
for old in ROOT.glob("_shot_*.png"):
    old.unlink()

app = AUBRoutineApp()
SCHEDULE: list[tuple[float, object]] = []
CURSOR = 0.0


def add(delay: float, action) -> None:
    global CURSOR
    CURSOR += delay
    SCHEDULE.append((CURSOR, action))


def shot(name: str):
    def capture():
        Window.screenshot(name=f"_shot_{name}.png")
        Clock.schedule_once(lambda *_: _collect(name), 0.35)
    return capture


def _collect(name: str) -> None:
    produced = sorted(ROOT.glob(f"_shot_{name}*.png"))
    if not produced:
        print(f"MISSING SHOT {name}", flush=True)
        return
    target = SHOTS / f"{name}.png"
    if target.exists():
        target.unlink()
    produced[-1].rename(target)
    for extra in produced[:-1]:
        extra.unlink()
    print(f"SHOT {target.name}", flush=True)


def go(role: str):
    return lambda: app.show_dashboard(role)


def panel(key: str):
    def run():
        screen = app.dashboard
        if screen is not None:
            screen.show(key)
    return run


def disable_transition():
    app.sm.transition = NoTransition()
    app.toasts.clear_widgets()


def open_modal():
    from aub_routine.ui.modals import AlertModal

    AlertModal(title="Export complete",
               message="AUB_Class_Routine_Section_A.pdf was saved to the exports folder. "
                       "Open it from the notification to print or share.").open()


def open_session_form():
    screen = app.coordinator
    if screen.panel is not None and hasattr(screen.panel, "_open_form"):
        screen.panel._open_form()


def open_picker():
    from aub_routine.ui.modals import PickerModal

    PickerModal(
        title="Room",
        options=[("R-001", "C-201 · Classroom, 45 seats"),
                 ("R-002", "C-202 · Classroom, 45 seats"),
                 ("R-005", "LAB-1 · Lab, 30 seats"),
                 ("R-006", "LAB-2 · Lab, 30 seats")],
        selected="R-001",
        on_pick=lambda value: None,
    ).open()


def set_window(size):
    def run():
        Window.size = size
    return run


def teacher_mode():
    screen = app.coordinator
    screen.routine_mode = "teacher"
    screen.rebuild()


def section_mode():
    screen = app.coordinator
    screen.routine_mode = "section"
    screen.rebuild()


def show_toast():
    app.notify("Class routine PDF saved · AUB_Class_Routine_All_2026-11-03.pdf",
               kind="success", action_label="Open", action=lambda: None, duration=30)


def close_modals():
    from kivy.uix.modalview import ModalView

    for child in list(Window.children):
        if isinstance(child, ModalView):
            child.dismiss()


def do_login():
    admin = next(u for u in app.service.users if u.username == "admin")
    app.login(admin)


add(1.5, disable_transition)
add(0.3, shot("00_login"))
add(0.3, do_login)
add(0.5, shot("01_dashboard"))
add(0.3, go("admin"))
add(0.6, shot("01b_admin_users"))
add(0.3, panel("roles"))
add(0.5, shot("01c_admin_roles"))
add(0.3, panel("departments"))
add(0.5, shot("01d_admin_departments"))
add(0.3, go("coordinator"))
add(0.7, shot("02_coordinator_overview"))
add(0.3, panel("teachers"))
add(0.6, shot("03_teachers"))
add(0.3, panel("rooms"))
add(0.6, shot("04_rooms"))
add(0.3, panel("courses"))
add(0.6, shot("05_courses"))
add(0.3, panel("routine"))
add(0.7, shot("06_routine"))
add(0.3, teacher_mode)
add(0.6, shot("06b_routine_teacher"))
add(0.2, section_mode)
add(0.2, set_window((1180, 760)))
add(0.6, shot("06c_routine_small"))
add(0.2, set_window((1400, 880)))
add(0.3, panel("overview"))
add(0.5, shot("02b_overview_small_restore"))
add(0.2, panel("routine"))
add(0.2, open_session_form)
add(0.7, shot("07_session_form"))
add(0.2, close_modals)
add(0.3, open_picker)
add(0.6, shot("08_picker"))
add(0.2, close_modals)
add(0.3, panel("rooms_status"))
add(0.7, shot("09_room_status"))
add(0.4, go("teacher"))
add(0.7, shot("10_teacher_schedule"))
add(0.3, panel("tests"))
add(0.6, shot("11_teacher_tests"))
add(0.3, panel("test_routine"))
add(0.6, shot("12_test_routine"))
add(0.4, go("student"))
add(0.7, shot("13_student_routine"))
add(0.3, panel("tests"))
add(0.6, shot("14_student_tests"))
add(0.2, set_window((1180, 760)))
add(0.6, shot("14b_student_small"))
add(0.2, set_window((1400, 880)))
add(0.3, show_toast)
add(0.6, shot("15b_toast"))
add(0.2, lambda: app.toasts.clear_widgets())
add(0.2, open_modal)
add(0.7, shot("15_modal"))
add(0.2, lambda: None)


def finish() -> None:
    print("SMOKE DONE", flush=True)
    app.stop()


def guard(fn) -> None:
    try:
        fn()
    except Exception:  # noqa: BLE001
        traceback.print_exc()


def main() -> None:
    for delay, action in SCHEDULE:
        Clock.schedule_once(lambda _dt, fn=action: guard(fn), delay)
    Clock.schedule_once(lambda *_: finish(), CURSOR + 0.8)
    app.run()


if __name__ == "__main__":
    main()
