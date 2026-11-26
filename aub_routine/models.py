"""Plain dataclasses mirroring the CSV schema.

Every entity is intentionally small and serialisable: storage converts each
instance to a flat ``dict[str, str]`` row and back, which keeps the CSV files
human-editable and Excel-friendly.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields, replace
from typing import Any, TypeVar

T = TypeVar("T")


@dataclass
class Department:
    department_id: str
    code: str
    name: str
    active: str = "Active"  # "Active" | "Inactive"

    @property
    def is_active(self) -> bool:
        return self.active == "Active"

    def updated(self, **changes: Any) -> "Department":
        return replace(self, **changes)


@dataclass
class Teacher:
    teacher_id: str
    name: str
    designation: str
    email: str
    phone: str
    department_id: str = ""

    def updated(self, **changes: Any) -> "Teacher":
        return replace(self, **changes)


@dataclass
class Room:
    room_id: str
    room_code: str
    room_type: str
    capacity: int
    building: str
    floor: str
    status: str = "Active"

    @property
    def is_lab(self) -> bool:
        return self.room_type.lower() == "lab"

    def updated(self, **changes: Any) -> "Room":
        return replace(self, **changes)


@dataclass
class Course:
    course_code: str
    title: str
    credit: float
    semester: str
    department_id: str = ""

    def updated(self, **changes: Any) -> "Course":
        return replace(self, **changes)


@dataclass
class Session:
    """One weekly class meeting."""

    session_id: str
    course_code: str
    teacher_id: str
    room_id: str
    day: str
    start_time: str
    end_time: str
    section: str
    semester: str

    def updated(self, **changes: Any) -> "Session":
        return replace(self, **changes)


@dataclass
class ClassTest:
    test_id: str
    course_code: str
    teacher_id: str
    room_id: str
    date: str  # ISO ``YYYY-MM-DD``
    start_time: str
    end_time: str
    test_type: str
    section: str
    semester: str
    notes: str = ""

    def updated(self, **changes: Any) -> "ClassTest":
        return replace(self, **changes)


@dataclass
class Role:
    """A dashboard shell plus a semicolon-separated permission set."""

    role_id: str
    name: str
    base_dashboard: str  # coordinator | teacher | student | admin
    permissions: str = ""
    is_builtin: bool = False

    @property
    def permission_set(self) -> set[str]:
        return {part.strip() for part in self.permissions.split(";") if part.strip()}

    def has(self, permission: str) -> bool:
        return permission in self.permission_set

    def updated(self, **changes: Any) -> "Role":
        return replace(self, **changes)


@dataclass
class User:
    user_id: str
    username: str
    password_hash: str = field(repr=False, default="")
    role_id: str = ""
    department_id: str = ""  # empty for Admin / unscoped roles
    teacher_id: str = ""
    active: bool = True
    must_change_password: bool = False
    created_at: str = ""
    last_login_at: str = ""

    def updated(self, **changes: Any) -> "User":
        return replace(self, **changes)

    def public_dict(self) -> dict[str, Any]:
        """Serialisation safe for logs/UI: never contains the password hash."""
        data = asdict(self)
        data.pop("password_hash", None)
        return data


def row_fields(cls: type) -> tuple[str, ...]:
    return tuple(f.name for f in fields(cls))


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in ("1", "true", "yes", "y", "on")


def to_row(obj: Any) -> dict[str, str]:
    """Flatten a dataclass into a CSV-safe string mapping."""
    row: dict[str, str] = {}
    for key, value in asdict(obj).items():
        if value is None:
            row[key] = ""
        elif isinstance(value, bool):
            row[key] = "true" if value else "false"
        else:
            row[key] = str(value)
    return row


def from_row(cls: type[T], row: dict[str, str], *, ints: tuple[str, ...] = (),
             floats: tuple[str, ...] = ()) -> T:
    """Build a dataclass from a CSV row, coercing numeric columns."""
    values: dict[str, Any] = {}
    for field in fields(cls):
        raw = (row.get(field.name) or "").strip()
        if field.name in ints:
            values[field.name] = int(float(raw)) if raw else 0
        elif field.name in floats:
            values[field.name] = float(raw) if raw else 0.0
        else:
            values[field.name] = raw
    return cls(**values)
