"""Plain dataclasses mirroring the CSV schema.

Every entity is intentionally small and serialisable: storage converts each
instance to a flat ``dict[str, str]`` row and back, which keeps the CSV files
human-editable and Excel-friendly.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields, replace
from typing import Any, TypeVar

T = TypeVar("T")


@dataclass
class Teacher:
    teacher_id: str
    name: str
    designation: str
    email: str
    phone: str
    department: str = "CSE"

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
    department: str = "CSE"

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


def row_fields(cls: type) -> tuple[str, ...]:
    return tuple(f.name for f in fields(cls))


def to_row(obj: Any) -> dict[str, str]:
    """Flatten a dataclass into a CSV-safe string mapping."""
    row: dict[str, str] = {}
    for key, value in asdict(obj).items():
        row[key] = "" if value is None else str(value)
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
