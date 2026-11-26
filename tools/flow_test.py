"""End-to-end UI flow test: drives the real Kivy widgets in a temp data dir.

Run with:  .venv\\Scripts\\python.exe tools/flow_test.py
Exits 0 when every assertion passes.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

DATA = Path(tempfile.mkdtemp(prefix="aub_flow_data_"))
EXPORTS = Path(tempfile.mkdtemp(prefix="aub_flow_pdf_"))
os.environ["AUB_DATA_DIR"] = str(DATA)
os.environ["AUB_EXPORT_DIR"] = str(EXPORTS)

from main import configure_kivy  # noqa: E402

configure_kivy()

from kivy.clock import Clock  # noqa: E402
from kivy.core.window import Window  # noqa: E402
from kivy.uix.modalview import ModalView  # noqa: E402
from kivy.uix.screenmanager import NoTransition  # noqa: E402

from aub_routine.app import AUBRoutineApp  # noqa: E402
from aub_routine.services import RoutineService  # noqa: E402
from aub_routine.storage import DataStore  # noqa: E402
from aub_routine.ui.modals import FormModal  # noqa: E402

# Pre-seed a test admin so the app boots straight into the login flow.
_pre = DataStore(DATA)
_pre.load()
_pre_svc = RoutineService(_pre)
if _pre_svc.needs_setup():
    _pre_svc.setup_admin("admin", "ZebraPass123")
    _pre.save_all()

app = AUBRoutineApp()
failures: list[str] = []
messages: list[tuple[str, str]] = []


def check(condition: bool, label: str) -> None:
    if condition:
        print(f"  PASS  {label}", flush=True)
    else:
        failures.append(label)
        print(f"  FAIL  {label}", flush=True)


def find_form() -> FormModal | None:
    for child in Window.children:
        if isinstance(child, FormModal):
            return child
    return None


def fill(modal: FormModal, values: dict[str, str]) -> None:
    for key, value in values.items():
        widget = modal.widget(key)
        if widget is None:
            raise AssertionError(f"form has no field {key!r}")
        widget.value = value


def clear_modals() -> None:
    for child in list(Window.children):
        if isinstance(child, ModalView):
            child.dismiss()


def run_flow() -> None:
    app.sm.transition = NoTransition()
    app.notify = lambda message, **kwargs: messages.append((message, kwargs.get("kind", "")))  # type: ignore[assignment]

    # ------------------------------------------------------------------ login
    admin = next(u for u in app.service.users if u.username == "admin")
    app.login(admin)
    check(app.current_user is admin, "admin login routes to a dashboard")

    # ---------------------------------------------------------------- coordinator
    app.show_dashboard("coordinator")
    screen = app.coordinator
    screen.show("teachers")
    panel = screen.panel
    check(panel is not None and panel.table.rows, "coordinator teacher table renders rows")

    panel._open_form()
    modal = find_form()
    check(modal is not None, "add-teacher modal opens")
    fill(modal, {
        "name": "Test Faculty",
        "designation": "Lecturer",
        "department_id": "D-001",
        "email": "test.faculty@aub.edu.bd",
        "phone": "01700-111222",
    })
    modal.submit()
    check(app.service.teacher_name("T-009") == "Test Faculty", "valid teacher is saved")
    check(any(t.name == "Test Faculty" for t in app.service.teachers), "teacher appears in service")

    screen.show("teachers")
    screen.panel._open_form()
    modal = find_form()
    fill(modal, {
        "name": "Test Faculty",
        "designation": "Lecturer",
        "department_id": "D-001",
        "email": "duplicate@aub.edu.bd",
        "phone": "01700-111222",
    })
    modal.submit()
    check(modal._banner.opacity == 1, "duplicate teacher shows an inline error")
    check(len(app.service.teachers) == 9, "duplicate teacher is not saved")
    clear_modals()

    # ------------------------------------------------------------------ routine
    screen.show("routine")
    panel = screen.panel
    before = len(app.service.sessions)
    panel._open_form(prefill={"day": "Sunday", "slot": "08:00-09:30", "section": "A"})
    modal = find_form()
    fill(modal, {
        "course_code": "CSE 401",
        "section": "A",
        "teacher_id": "T-003",
        "room_id": "R-004",
        "day": "Sunday",
        "slot": "08:00-09:30",
        "semester": "Fall 2026",
    })
    modal.submit()
    check(modal._banner.opacity == 1, "teacher clash is rejected in the form")
    check(len(app.service.sessions) == before, "clashing class is not created")
    fill(modal, {"teacher_id": "T-008"})
    modal.submit()
    check(len(app.service.sessions) == before + 1, "valid class is created")
    check(any(s.teacher_id == "T-008" and s.day == "Sunday" and s.start_time == "08:00"
              for s in app.service.sessions), "new class exists in the timetable")

    # ------------------------------------------------------------- room status
    screen.show("rooms_status")
    check(screen.panel is not None and screen.panel._grid_host.children,
          "live room status cards render")

    # ------------------------------------------------------------------- student
    app.show_dashboard("student")
    student = app.student
    student.set_section("A")
    messages.clear()
    student.export("class")
    student.export("test")
    student.export("both")
    pdfs = sorted(EXPORTS.glob("*.pdf"))
    check(len(pdfs) >= 4, f"student export wrote PDFs ({len(pdfs)})")
    check(all(kind == "success" for _msg, kind in messages), "export notifications are successful")
    check(any("Class routine PDF saved" in msg for msg, _kind in messages),
          "class PDF notification shown")

    # ------------------------------------------------------------------- teacher
    app.show_dashboard("teacher")
    teacher = app.teacher
    teacher.set_teacher("T-007")
    teacher.show("tests")
    panel = teacher.panel
    before_tests = len(app.service.tests)
    panel._open_form()
    modal = find_form()
    fill(modal, {
        "course_code": "CSE 401",
        "section": "B",
        "test_type": "Quiz",
        "room_id": "R-004",
        "date": "2026-12-07",
        "start_time": "09:00",
        "end_time": "09:30",
        "notes": "Pop quiz",
    })
    modal.submit()
    check(len(app.service.tests) == before_tests + 1, "teacher can add a class test")
    created = [t for t in app.service.tests if t.date == "2026-12-07"]
    check(bool(created) and created[0].teacher_id == "T-007", "new test belongs to the teacher")
    teacher.show("test_routine")
    check(bool(teacher.panel.table.rows), "consolidated test routine renders")

    clear_modals()


def finish() -> None:
    app.store.save_all()
    app.stop()


def guarded() -> None:
    try:
        run_flow()
    except Exception:  # noqa: BLE001
        failures.append("unexpected exception")
        traceback.print_exc()
    finally:
        Clock.schedule_once(lambda *_: finish(), 0.3)


Clock.schedule_once(lambda *_: guarded(), 1.4)
app.run()

# --------------------------------------------------------------- offline verification
print("\nReloading CSVs from disk...", flush=True)
reloaded = DataStore(DATA)
issues = reloaded.load()
print(f"rows: teachers={len(reloaded.teachers.all())} rooms={len(reloaded.rooms.all())} "
      f"sessions={len(reloaded.sessions.all())} tests={len(reloaded.tests.all())} issues={len(issues)}")
check(any(t.name == "Test Faculty" for t in reloaded.teachers.all()),
      "new teacher persisted to CSV")
check(len(reloaded.sessions.all()) == 40, "new class persisted to CSV")
check(any(t.date == "2026-12-07" for t in reloaded.tests.all()), "new test persisted to CSV")

shutil.rmtree(DATA, ignore_errors=True)
shutil.rmtree(EXPORTS, ignore_errors=True)

if failures:
    print("\nFAILURES:")
    for failure in failures:
        print(" -", failure)
    sys.exit(1)
print("\nALL UI FLOW CHECKS PASSED")
