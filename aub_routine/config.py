"""Application-wide constants and filesystem helpers.

Paths are resolved lazily so tests (and portable installs) can redirect the
data directory through environment variables without reloading the module.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "AUB Class Routine Manager"
APP_SHORT = "AUB Routine"
APP_VERSION = "1.1.0"

UNIVERSITY = "Asian University of Bangladesh"
DEPARTMENT = "Department of Computer Science & Engineering"
DEFAULT_SEMESTER = "Fall 2026"

# AUB's academic week runs Sunday-Friday; Saturday is the only off day.
DAYS: tuple[str, ...] = ("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday")
DAY_SHORT: dict[str, str] = {
    "Sunday": "Sun",
    "Monday": "Mon",
    "Tuesday": "Tue",
    "Wednesday": "Wed",
    "Thursday": "Thu",
    "Friday": "Fri",
    "Saturday": "Sat",
}
OFF_DAYS: tuple[str, ...] = ("Saturday",)

# Standard CSE department slots (start, end) in 24h ``HH:MM`` form.
TIME_SLOTS: tuple[tuple[str, str], ...] = (
    ("08:00", "09:30"),
    ("09:40", "11:10"),
    ("11:20", "12:50"),
    ("13:30", "15:00"),
    ("15:10", "16:40"),
    ("16:50", "18:20"),
)

SECTIONS: tuple[str, ...] = ("A", "B")
ROOM_TYPES: tuple[str, ...] = ("Classroom", "Lab")
ROOM_STATES: tuple[str, ...] = ("Active", "Maintenance")
TEST_TYPES: tuple[str, ...] = ("Class Test", "Quiz", "Midterm")
DESIGNATIONS: tuple[str, ...] = (
    "Professor",
    "Associate Professor",
    "Assistant Professor",
    "Senior Lecturer",
    "Lecturer",
)

CSV_FILES = {
    "departments": "departments.csv",
    "teachers": "teachers.csv",
    "rooms": "rooms.csv",
    "courses": "courses.csv",
    "sessions": "schedules.csv",
    "tests": "tests.csv",
    "roles": "roles.csv",
    "users": "users.csv",
}

# Permission flags enforced by the service layer for every mutating action.
PERMISSIONS: tuple[str, ...] = (
    "manage_users",
    "reset_other_passwords",
    "manage_roles",
    "manage_departments",
    "manage_routine",
    "view_routine",
    "export_pdf",
)

DASHBOARDS: tuple[str, ...] = ("coordinator", "teacher", "student", "admin")


def project_root() -> Path:
    """Return the directory that contains ``main.py``."""
    return Path(__file__).resolve().parent.parent


def is_frozen() -> bool:
    """True when running from a PyInstaller build."""
    return bool(getattr(sys, "frozen", False))


def install_dir() -> Path:
    """Folder that holds the installed executable (or the source checkout)."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return project_root()


def resource_path(*parts: str) -> Path:
    """Resolve a bundled read-only resource (works in source and frozen builds)."""
    base = Path(getattr(sys, "_MEIPASS", project_root()))
    return base.joinpath(*parts)


def portable_mode() -> bool:
    """A frozen install becomes portable when ``portable.txt`` sits next to the exe."""
    return is_frozen() and (install_dir() / "portable.txt").exists()


def _user_data_root() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / APP_NAME
    return Path.home() / "AppData" / "Local" / APP_NAME


def data_dir() -> Path:
    """Directory holding the CSV database.

    Priority: ``AUB_DATA_DIR`` → portable folder → per-user AppData (installed
    build) → the project's ``data`` folder (source checkout).
    """
    override = os.environ.get("AUB_DATA_DIR")
    if override:
        return Path(override).expanduser()
    if portable_mode():
        return install_dir() / "data"
    if is_frozen():
        return _user_data_root() / "data"
    return project_root() / "data"


def export_dir() -> Path:
    """Directory for generated PDFs (same resolution rules as :func:`data_dir`)."""
    override = os.environ.get("AUB_EXPORT_DIR")
    if override:
        return Path(override).expanduser()
    if portable_mode():
        return install_dir() / "exports"
    if is_frozen():
        return _user_data_root() / "exports"
    return project_root() / "exports"


def slot_labels() -> tuple[str, ...]:
    return tuple(f"{start} - {end}" for start, end in TIME_SLOTS)
