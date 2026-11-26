"""CSV persistence layer.

Each table is loaded into memory once, mutated by the service layer and written
back atomically (temp file + ``os.replace``) so a crash can never leave a
half-written CSV behind. Files stay plain UTF-8 CSV so they can be inspected or
edited in Excel.
"""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Generic, Iterable, TypeVar

from . import config
from .models import (ClassTest, Course, Department, Role, Room, Session, Teacher, User,
                     _truthy)
from .seed import build_seed

T = TypeVar("T")


class StorageError(RuntimeError):
    """Raised when a CSV file cannot be read or written."""


@dataclass(frozen=True)
class DataIssue:
    """A recoverable problem found while reading a CSV file."""

    source: str
    line: int
    message: str

    def __str__(self) -> str:  # pragma: no cover - display helper
        return f"{self.source} (line {self.line}): {self.message}"


class CsvTable(Generic[T]):
    """A typed view over one CSV file."""

    def __init__(
        self,
        path: Path,
        fields: tuple[str, ...],
        factory: Callable[[dict[str, str]], T],
        key: Callable[[T], str],
        name: str = "",
    ) -> None:
        self.path = path
        self.name = name or path.stem
        self.fields = fields
        self._factory = factory
        self._key = key
        self.items: list[T] = []
        self.issues: list[DataIssue] = []

    # ------------------------------------------------------------------ read
    def read(self) -> list[T]:
        self.issues = []
        if not self.path.exists():
            self.items = []
            return self.items

        text_rows, encoding = _read_text_rows(self.path)
        if not text_rows:
            self.items = []
            return self.items

        header = [cell.strip() for cell in text_rows[0]]
        missing = [name for name in self.fields if name not in header]
        if missing:
            self.issues.append(
                DataIssue(self.path.name, 1, f"missing column(s): {', '.join(missing)}")
            )
        seen: dict[str, T] = {}
        for line_no, raw in enumerate(text_rows[1:], start=2):
            row = {name: (raw[i] if i < len(raw) else "") for i, name in enumerate(header)}
            if not any((value or "").strip() for value in row.values()):
                continue
            try:
                item = self._factory({k: (v or "") for k, v in row.items() if k})
            except Exception as exc:  # noqa: BLE001 - surface bad rows, keep going
                self.issues.append(DataIssue(self.path.name, line_no, f"skipped row ({exc})"))
                continue
            key = self._key(item)
            if not key:
                self.issues.append(DataIssue(self.path.name, line_no, "skipped row (empty id)"))
                continue
            if key in seen:
                self.issues.append(
                    DataIssue(self.path.name, line_no, f"duplicate id '{key}' ignored")
                )
                continue
            seen[key] = item
        self.items = list(seen.values())
        if encoding not in ("utf-8", "utf-8-sig") and self.items:
            self.issues.append(
                DataIssue(self.path.name, 0, f"read as {encoding}; re-saved as UTF-8")
            )
        return self.items

    # ----------------------------------------------------------------- write
    def write(self, items: Iterable[T] | None = None) -> None:
        if items is not None:
            self.items = list(items)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_name(self.path.name + ".tmp")
        try:
            with tmp_path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=self.fields, extrasaction="ignore")
                writer.writeheader()
                for item in self.items:
                    writer.writerow(_as_row(item, self.fields))
            os.replace(tmp_path, self.path)
        except OSError as exc:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:  # pragma: no cover - best effort
                    pass
            raise StorageError(
                f"Could not save {self.path.name}. Close the file if it is open in Excel."
            ) from exc

    # ------------------------------------------------------------------ CRUD
    def make(self, row: dict[str, str]) -> T:
        """Build an item from a raw row (used by seeding)."""
        return self._factory(row)

    def all(self) -> list[T]:
        return list(self.items)

    def get(self, key: str) -> T | None:
        for item in self.items:
            if self._key(item) == key:
                return item
        return None

    def upsert(self, item: T) -> None:
        key = self._key(item)
        for index, existing in enumerate(self.items):
            if self._key(existing) == key:
                self.items[index] = item
                return
        self.items.append(item)

    def delete(self, key: str) -> bool:
        for index, item in enumerate(self.items):
            if self._key(item) == key:
                del self.items[index]
                return True
        return False


def _as_row(item: object, fields: tuple[str, ...]) -> dict[str, str]:
    from .models import to_row

    row = to_row(item)
    return {name: row.get(name, "") for name in fields}


def _department_name_for(code: str) -> str:
    known = {
        "CSE": "Department of Computer Science & Engineering",
        "EEE": "Department of Electrical & Electronic Engineering",
        "ECE": "Department of Electrical & Computer Engineering",
        "ME": "Department of Mechanical Engineering",
        "CE": "Department of Civil Engineering",
    }
    key = code.strip().upper()
    if key in known:
        return known[key]
    return " ".join(word.capitalize() for word in key.split()) or code


def _read_text_rows(path: Path) -> tuple[list[list[str]], str]:
    """Read a CSV defensively, tolerating BOMs and legacy Windows encodings."""
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            with path.open("r", encoding=encoding, newline="") as handle:
                return [row for row in csv.reader(handle)], encoding
        except UnicodeDecodeError:
            continue
        except OSError as exc:
            raise StorageError(f"Could not read {path.name}: {exc}") from exc
    raise StorageError(f"Could not decode {path.name}; expected UTF-8 or Windows-1252 text.")


class DataStore:
    """Owns every CSV table plus first-run seeding."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = Path(data_dir) if data_dir else config.data_dir()
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.departments = CsvTable[Department](
            self.data_dir / config.CSV_FILES["departments"],
            ("department_id", "code", "name", "active"),
            lambda row: Department(
                department_id=row.get("department_id", ""),
                code=row.get("code", ""),
                name=row.get("name", ""),
                active=row.get("active", "") or "Active",
            ),
            lambda item: item.department_id,
            name="departments",
        )
        self.teachers = CsvTable[Teacher](
            self.data_dir / config.CSV_FILES["teachers"],
            ("teacher_id", "name", "designation", "email", "phone", "department_id"),
            lambda row: Teacher(**{k: row.get(k, "") for k in (
                "teacher_id", "name", "designation", "email", "phone", "department_id")}),
            lambda item: item.teacher_id,
            name="teachers",
        )
        self.rooms = CsvTable[Room](
            self.data_dir / config.CSV_FILES["rooms"],
            ("room_id", "room_code", "room_type", "capacity", "building", "floor", "status"),
            lambda row: Room(
                room_id=row.get("room_id", ""),
                room_code=row.get("room_code", ""),
                room_type=row.get("room_type", "") or "Classroom",
                capacity=int(float(row.get("capacity") or 0)),
                building=row.get("building", ""),
                floor=row.get("floor", ""),
                status=row.get("status", "") or "Active",
            ),
            lambda item: item.room_id,
            name="rooms",
        )
        self.courses = CsvTable[Course](
            self.data_dir / config.CSV_FILES["courses"],
            ("course_code", "title", "credit", "semester", "department_id"),
            lambda row: Course(
                course_code=row.get("course_code", ""),
                title=row.get("title", ""),
                credit=float(row.get("credit") or 0),
                semester=row.get("semester", ""),
                department_id=row.get("department_id", "") or "",
            ),
            lambda item: item.course_code,
            name="courses",
        )
        self.sessions = CsvTable[Session](
            self.data_dir / config.CSV_FILES["sessions"],
            ("session_id", "course_code", "teacher_id", "room_id", "day",
             "start_time", "end_time", "section", "semester"),
            lambda row: Session(**{k: row.get(k, "") for k in (
                "session_id", "course_code", "teacher_id", "room_id", "day",
                "start_time", "end_time", "section", "semester")}),
            lambda item: item.session_id,
            name="sessions",
        )
        self.tests = CsvTable[ClassTest](
            self.data_dir / config.CSV_FILES["tests"],
            ("test_id", "course_code", "teacher_id", "room_id", "date",
             "start_time", "end_time", "test_type", "section", "semester", "notes"),
            lambda row: ClassTest(**{k: row.get(k, "") for k in (
                "test_id", "course_code", "teacher_id", "room_id", "date",
                "start_time", "end_time", "test_type", "section", "semester", "notes")}),
            lambda item: item.test_id,
            name="tests",
        )
        self.roles = CsvTable[Role](
            self.data_dir / config.CSV_FILES["roles"],
            ("role_id", "name", "base_dashboard", "permissions", "is_builtin"),
            lambda row: Role(
                role_id=row.get("role_id", ""),
                name=row.get("name", ""),
                base_dashboard=row.get("base_dashboard", "") or "student",
                permissions=row.get("permissions", ""),
                is_builtin=_truthy(row.get("is_builtin")),
            ),
            lambda item: item.role_id,
            name="roles",
        )
        self.users = CsvTable[User](
            self.data_dir / config.CSV_FILES["users"],
            ("user_id", "username", "password_hash", "role_id", "department_id",
             "teacher_id", "active", "must_change_password", "created_at", "last_login_at"),
            lambda row: User(
                user_id=row.get("user_id", ""),
                username=row.get("username", ""),
                password_hash=row.get("password_hash", ""),
                role_id=row.get("role_id", ""),
                department_id=row.get("department_id", ""),
                teacher_id=row.get("teacher_id", ""),
                active=_truthy(row.get("active", "true")),
                must_change_password=_truthy(row.get("must_change_password")),
                created_at=row.get("created_at", ""),
                last_login_at=row.get("last_login_at", ""),
            ),
            lambda item: item.user_id,
            name="users",
        )

        self.issues: list[DataIssue] = []
        self.seeded = False
        self.migration_report: list[str] = []

    # ----------------------------------------------------------------- setup
    @property
    def tables(self) -> tuple[CsvTable, ...]:
        return (self.departments, self.teachers, self.rooms, self.courses,
                self.sessions, self.tests, self.roles, self.users)

    @property
    def routine_tables(self) -> tuple[CsvTable, ...]:
        return (self.teachers, self.rooms, self.courses, self.sessions, self.tests)

    def load(self) -> list[DataIssue]:
        """Seed on a truly fresh install, migrate legacy data, then read all tables."""
        if not any(table.path.exists() for table in self.routine_tables):
            self._apply_seed()
        else:
            for table in self.routine_tables:
                if not table.path.exists():
                    table.write([])

        self._ensure_directory_table()
        self._migrate_legacy()
        self._ensure_builtin_roles()
        for table in (self.roles, self.users):
            if not table.path.exists():
                table.write([])

        self.issues = []
        for table in self.tables:
            table.read()
            self.issues.extend(table.issues)
        self.issues.extend(self._migration_issues())
        return self.issues

    def _apply_seed(self) -> None:
        seed = build_seed()
        for name, table in (
            ("departments", self.departments),
            ("teachers", self.teachers),
            ("rooms", self.rooms),
            ("courses", self.courses),
            ("sessions", self.sessions),
            ("tests", self.tests),
            ("users", self.users),
        ):
            rows = seed.get(name, [])
            items = [table.make(row) for row in rows]
            table.write(items)
        self.seeded = True

    # --------------------------------------------------------------- migration
    def _ensure_directory_table(self) -> None:
        """Guarantee departments.csv exists, deriving it from legacy text values."""
        if self.departments.path.exists():
            return
        mapping = self._legacy_department_map()
        if not mapping:
            mapping = {"CSE": "Department of Computer Science & Engineering"}
        items = [
            Department(department_id=f"D-{index:03d}", code=code, name=name)
            for index, (code, name) in enumerate(mapping.items(), start=1)
        ]
        self.departments.write(items)

    def _legacy_department_map(self) -> dict[str, str]:
        """Distinct free-text department values found in legacy teachers/courses CSVs."""
        found: dict[str, str] = {}
        for filename, column in (("teachers.csv", "department"), ("courses.csv", "department")):
            path = self.data_dir / filename
            if not path.exists():
                continue
            try:
                text_rows, _enc = _read_text_rows(path)
            except StorageError:
                continue
            if not text_rows:
                continue
            header = [cell.strip() for cell in text_rows[0]]
            if column not in header or "department_id" in header:
                continue
            idx = header.index(column)
            for raw in text_rows[1:]:
                value = (raw[idx] if idx < len(raw) else "").strip()
                if value and value.casefold() not in {k.casefold() for k in found}:
                    found[value.upper()] = _department_name_for(value)
        # Prefer CSE first for stable ids.
        ordered = {"CSE": found.pop("CSE", "Department of Computer Science & Engineering")}
        ordered.update(found)
        return ordered

    def _migrate_legacy(self) -> None:
        """Rewrite teachers/courses CSVs that still carry a free-text ``department``
        column into ``department_id`` foreign keys, and flag rows that need review."""
        if not self.migration_report:
            self.migration_report = [f"Migration run {datetime.now():%Y-%m-%d %H:%M:%S}"]
        mapping = self._legacy_department_map()
        # Build code -> id from the departments table written by _ensure_directory_table.
        if not self.departments.items:
            self.departments.read()
        dept_ids: dict[str, str] = {
            dept.code.casefold(): dept.department_id for dept in self.departments.items
        }

        for filename in ("teachers.csv", "courses.csv"):
            path = self.data_dir / filename
            if not path.exists():
                continue
            try:
                text_rows, _enc = _read_text_rows(path)
            except StorageError:
                continue
            if not text_rows:
                continue
            header = [cell.strip() for cell in text_rows[0]]
            if "department_id" in header or "department" not in header:
                continue
            idx = header.index("department")
            new_header = ["department_id" if cell == "department" else cell for cell in header]
            out_rows = [new_header]
            for raw in text_rows[1:]:
                row = list(raw) + [""] * (len(header) - len(raw))
                legacy = (row[idx] or "").strip()
                dept_id = dept_ids.get(legacy.casefold(), "")
                if legacy and not dept_id:
                    self.migration_report.append(
                        f"{filename}: unknown department '{legacy}' left unmapped")
                row[idx] = dept_id
                out_rows.append(row)
            tmp = path.with_name(path.name + ".tmp")
            with tmp.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerows(out_rows)
            os.replace(tmp, path)
            self.migration_report.append(f"{filename}: department -> department_id rewritten")

        # Flag legacy section-C rows; they stay in the file but fail validation on edit.
        for filename, column in (("schedules.csv", "section"), ("tests.csv", "section")):
            path = self.data_dir / filename
            if not path.exists():
                continue
            try:
                text_rows, _enc = _read_text_rows(path)
            except StorageError:
                continue
            if not text_rows:
                continue
            header = [cell.strip() for cell in text_rows[0]]
            if column not in header:
                continue
            idx = header.index(column)
            count = sum(
                1 for raw in text_rows[1:]
                if idx < len(raw) and (raw[idx] or "").strip().upper() not in ("A", "B", "")
            )
            if count:
                self.migration_report.append(
                    f"{filename}: {count} row(s) use a retired section (e.g. 'C'); "
                    "reassign them to section A or B")

        if len(self.migration_report) > 1:
            report_path = self.data_dir / "migration_report.txt"
            try:
                report_path.write_text("\n".join(self.migration_report) + "\n",
                                       encoding="utf-8")
            except OSError:
                pass

    def _migration_issues(self) -> list[DataIssue]:
        issues: list[DataIssue] = []
        for line in self.migration_report[1:]:
            issues.append(DataIssue("migration", 0, line))
        return issues

    def _ensure_builtin_roles(self) -> None:
        """Create the four built-in roles when roles.csv is missing or incomplete."""
        if not self.roles.path.exists():
            self.roles.write([])
        self.roles.read()
        existing = {role.role_id for role in self.roles.items}
        builtin = [
            Role("ROLE-ADMIN", "Admin", "admin", ";".join(config.PERMISSIONS), True),
            Role("ROLE-COORD", "Coordinator", "coordinator",
                 "view_routine;manage_routine;export_pdf", True),
            Role("ROLE-TEACHER", "Teacher", "teacher",
                 "view_routine;manage_routine", True),
            Role("ROLE-STUDENT", "Student", "student",
                 "view_routine;export_pdf", True),
        ]
        changed = False
        for role in builtin:
            current = next((r for r in self.roles.items if r.role_id == role.role_id), None)
            if current is None:
                self.roles.upsert(role)
                changed = True
            elif (current.base_dashboard != role.base_dashboard
                  or current.permissions != role.permissions
                  or not current.is_builtin):
                self.roles.upsert(role.updated())
                changed = True
        if changed:
            self.roles.write()

    # ------------------------------------------------------------------ save
    def save(self, table_name: str | None = None) -> None:
        targets = (
            self.tables
            if table_name is None
            else tuple(table for table in self.tables if table.name == table_name)
        )
        if table_name is not None and not targets:
            raise StorageError(f"Unknown table '{table_name}'.")
        for table in targets:
            table.write()

    def save_all(self) -> None:
        self.save(None)
