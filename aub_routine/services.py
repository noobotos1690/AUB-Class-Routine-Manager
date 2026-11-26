"""Business rules: validation, conflict detection, CRUD and live room status.

The UI never touches CSV files directly; it talks to :class:`RoutineService`,
which mutates the in-memory tables and persists the affected table immediately.
That gives us "save state on exit" for free and keeps every mutation atomic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Iterable, Sequence

from . import config, passwords
from .config import DAYS, DEFAULT_SEMESTER, OFF_DAYS, PERMISSIONS, SECTIONS, TEST_TYPES
from .models import ClassTest, Course, Department, Role, Room, Session, Teacher, User
from .storage import DataStore


class ValidationError(ValueError):
    """User-correctable input problem, optionally tied to a form field."""

    def __init__(self, message: str, field_name: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.field_name = field_name


# --------------------------------------------------------------------------- time
def parse_time(value: str) -> int:
    """Convert ``HH:MM`` into minutes after midnight."""
    text = (value or "").strip()
    try:
        hours, minutes = text.split(":", 1)
        parsed = time(int(hours), int(minutes))
    except (ValueError, TypeError) as exc:
        raise ValidationError(f"'{value}' is not a valid time (use HH:MM).") from exc
    return parsed.hour * 60 + parsed.minute


def format_time(value: str, *, am_pm: bool = True) -> str:
    try:
        minutes = parse_time(value)
    except ValidationError:
        return value or "—"
    hours, mins = divmod(minutes, 60)
    if not am_pm:
        return f"{hours:02d}:{mins:02d}"
    suffix = "AM" if hours < 12 else "PM"
    display = hours % 12 or 12
    return f"{display:02d}:{mins:02d} {suffix}"


def minutes_to_time(minutes: int) -> str:
    hours, mins = divmod(int(minutes), 60)
    return f"{hours:02d}:{mins:02d}"


def times_overlap(start_a: int, end_a: int, start_b: int, end_b: int) -> bool:
    return start_a < end_b and start_b < end_a


def parse_date(value: str) -> date:
    try:
        return date.fromisoformat((value or "").strip())
    except (ValueError, TypeError) as exc:
        raise ValidationError("Enter a valid date (YYYY-MM-DD).") from exc


def format_date(value: str) -> str:
    try:
        parsed = parse_date(value)
    except ValidationError:
        return value or "—"
    return parsed.strftime("%d %b %Y")


def weekday_name(value: str) -> str:
    return parse_date(value).strftime("%A")


# --------------------------------------------------------------------------- models
@dataclass
class RoomStatus:
    room: Room
    state: str  # Occupied | Available | Maintenance
    current: Session | None = None
    next_session: Session | None = None
    next_label: str = ""
    classes_today: int = 0

    @property
    def is_occupied(self) -> bool:
        return self.state == "Occupied"


@dataclass
class Snapshot:
    """Everything the dashboards need at a glance."""

    teachers: list[Teacher] = field(default_factory=list)
    rooms: list[Room] = field(default_factory=list)
    courses: list[Course] = field(default_factory=list)
    sessions: list[Session] = field(default_factory=list)
    tests: list[ClassTest] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)


class RoutineService:
    def __init__(self, store: DataStore) -> None:
        self.store = store
        self.actor: User | None = None  # set at login; None = unrestricted (tests/tools)
        self._login_attempts: dict[str, tuple[int, float]] = {}
        self._reload_maps()

    # ------------------------------------------------------------------ lookups
    def _reload_maps(self) -> None:
        self._teachers = {t.teacher_id: t for t in self.store.teachers.all()}
        self._rooms = {r.room_id: r for r in self.store.rooms.all()}
        self._courses = {c.course_code.upper(): c for c in self.store.courses.all()}
        self._departments = {d.department_id: d for d in self.store.departments.all()}
        self._roles = {r.role_id: r for r in self.store.roles.all()}
        self._users = {u.username.casefold(): u for u in self.store.users.all()}

    def refresh(self) -> None:
        self._reload_maps()

    @property
    def teachers(self) -> list[Teacher]:
        return sorted(self.store.teachers.all(), key=lambda t: t.teacher_id)

    @property
    def rooms(self) -> list[Room]:
        return sorted(self.store.rooms.all(), key=lambda r: r.room_code)

    @property
    def courses(self) -> list[Course]:
        return sorted(self.store.courses.all(), key=lambda c: c.course_code)

    @property
    def sessions(self) -> list[Session]:
        return sorted(self.store.sessions.all(), key=lambda s: (day_index(s.day), parse_time(s.start_time), s.room_id))

    @property
    def tests(self) -> list[ClassTest]:
        return sorted(self.store.tests.all(), key=lambda t: (t.date, parse_time(t.start_time)))

    def teacher(self, teacher_id: str) -> Teacher | None:
        return self._teachers.get(teacher_id)

    def room(self, room_id: str) -> Room | None:
        return self._rooms.get(room_id)

    def course(self, code: str) -> Course | None:
        return self._courses.get((code or "").strip().upper())

    # ------------------------------------------------------------- departments
    @property
    def departments(self) -> list[Department]:
        return sorted(self.store.departments.all(), key=lambda d: d.code)

    def department(self, department_id: str) -> Department | None:
        return self._departments.get(department_id)

    def department_name(self, department_id: str) -> str:
        dept = self.department(department_id)
        return dept.name if dept else ""

    def department_label(self, department_id: str) -> str:
        dept = self.department(department_id)
        return f"{dept.code} · {dept.name}" if dept else (department_id or "—")

    def department_options(self, *, active_only: bool = False) -> list[tuple[str, str]]:
        depts = [d for d in self.departments if not active_only or d.is_active]
        return [(d.department_id, f"{d.code} — {d.name}") for d in depts]

    def course_department(self, code: str) -> str:
        course = self.course(code)
        return course.department_id if course else ""

    def _require_department(self, department_id: str | None, field_name: str = "department_id") -> str:
        dept_id = (department_id or "").strip()
        dept = self.department(dept_id)
        if not dept:
            raise ValidationError("Pick a department from the list.", field_name)
        if not dept.is_active:
            raise ValidationError(f"{dept.code} is inactive.", field_name)
        return dept_id

    # ------------------------------------------------------- department scoping
    def _dept_filter(self, department_id: str | None) -> str | None:
        """None / '' means 'all departments'; otherwise scope to one id."""
        if not department_id:
            return None
        return department_id if self.department(department_id) else None

    def courses_for_department(self, department_id: str | None = None) -> list[Course]:
        scope = self._dept_filter(department_id)
        if scope is None:
            return self.courses
        return [c for c in self.courses if c.department_id == scope]

    def teachers_for_department(self, department_id: str | None = None) -> list[Teacher]:
        scope = self._dept_filter(department_id)
        if scope is None:
            return self.teachers
        return [t for t in self.teachers if t.department_id == scope]

    def sessions_for_department(self, department_id: str | None = None) -> list[Session]:
        scope = self._dept_filter(department_id)
        if scope is None:
            return self.sessions
        dept_courses = {c.course_code.upper() for c in self.courses
                        if c.department_id == scope}
        return [s for s in self.sessions if s.course_code.upper() in dept_courses]

    def tests_for_department(self, department_id: str | None = None) -> list[ClassTest]:
        scope = self._dept_filter(department_id)
        if scope is None:
            return self.tests
        dept_courses = {c.course_code.upper() for c in self.courses
                        if c.department_id == scope}
        return [t for t in self.tests if t.course_code.upper() in dept_courses]

    def teacher_name(self, teacher_id: str) -> str:
        teacher = self.teacher(teacher_id)
        return teacher.name if teacher else teacher_id or "—"

    def room_code(self, room_id: str) -> str:
        room = self.room(room_id)
        return room.room_code if room else room_id or "—"

    def course_title(self, code: str) -> str:
        course = self.course(code)
        return course.title if course else "Unknown course"

    def course_credit(self, code: str) -> float:
        course = self.course(code)
        return course.credit if course else 0.0

    def teacher_options(self) -> list[tuple[str, str]]:
        return [(t.teacher_id, t.name) for t in self.teachers]

    def room_options(self, *, active_only: bool = False) -> list[tuple[str, str]]:
        rooms = [r for r in self.rooms if not active_only or r.status == "Active"]
        return [(r.room_id, r.room_code) for r in rooms]

    def course_options(self) -> list[tuple[str, str]]:
        return [(c.course_code, f"{c.course_code} · {c.title}") for c in self.courses]

    def semester(self) -> str:
        semesters = [c.semester for c in self.courses if c.semester]
        return semesters[0] if semesters else DEFAULT_SEMESTER

    # -------------------------------------------------------------------- stats
    def snapshot(self) -> Snapshot:
        issues = [str(issue) for issue in self.store.issues]
        return Snapshot(
            teachers=self.teachers,
            rooms=self.rooms,
            courses=self.courses,
            sessions=self.sessions,
            tests=self.tests,
            issues=issues,
        )

    def stats(self, department_id: str | None = None) -> dict[str, int]:
        scope = self._dept_filter(department_id)
        teachers = self.teachers_for_department(scope)
        courses = self.courses_for_department(scope)
        sessions = self.sessions_for_department(scope)
        tests = self.tests_for_department(scope)
        active_rooms = [r for r in self.rooms if r.status == "Active"]
        return {
            "teachers": len(teachers),
            "rooms": len(self._rooms),
            "labs": len([r for r in self._rooms.values() if r.is_lab]),
            "active_rooms": len(active_rooms),
            "sessions": len(sessions),
            "tests": len(tests),
            "courses": len(courses),
        }

    # -------------------------------------------------------------- permissions
    def role(self, role_id: str) -> Role | None:
        return self._roles.get(role_id)

    @property
    def roles(self) -> list[Role]:
        return sorted(self.store.roles.all(), key=lambda r: r.name)

    @property
    def users(self) -> list[User]:
        return sorted(self.store.users.all(), key=lambda u: u.username.casefold())

    def can(self, user: User | None, permission: str) -> bool:
        if user is None:
            return True  # unrestricted system context (tests, tools, migrations)
        role = self.role(user.role_id)
        return role is not None and role.has(permission)

    def _check(self, permission: str) -> None:
        """Enforce a permission for the logged-in actor on mutating calls."""
        if self.actor is not None and not self.can(self.actor, permission):
            raise ValidationError("You do not have permission to perform this action.")

    def require_admin_actor(self, actor: User | None) -> User:
        if actor is None or not actor.active:
            raise ValidationError("Sign in to continue.")
        if not self.can(actor, "manage_users"):
            raise ValidationError("Only an administrator can manage users and roles.")
        return actor

    # -------------------------------------------------------------------- auth
    def needs_setup(self) -> bool:
        """True when no active Admin account exists (first run / migration)."""
        return not any(
            self.can(u, "manage_users") and u.active
            for u in self.store.users.all()
        )

    def login(self, username: str, password: str) -> User | None:
        """Authenticate; returns the User or None. Never reveals which part failed."""
        import time as _time

        key = (username or "").strip().casefold()
        fails, locked_until = self._login_attempts.get(key, (0, 0.0))
        now = _time.monotonic()
        if fails >= 5 and now < locked_until:
            return None
        user = self._users.get(key)
        ok = (
            user is not None
            and user.active
            and user.password_hash
            and passwords.verify_password(password or "", user.password_hash)
        )
        if not ok:
            fails = fails + 1 if now >= locked_until else fails
            cooldown = 30.0 if fails >= 5 else 0.0
            self._login_attempts[key] = (fails, now + cooldown if cooldown else 0.0)
            return None
        self._login_attempts.pop(key, None)
        stamp = datetime.now().isoformat(timespec="seconds")
        self.store.users.upsert(user.updated(last_login_at=stamp))
        self.store.save("users")
        self._reload_maps()
        return self.store.users.get(user.user_id)

    def setup_admin(self, username: str, password: str) -> User:
        """Create the first administrator (only allowed while needs_setup())."""
        if not self.needs_setup():
            raise ValidationError("An administrator already exists.")
        return self._create_user_record(
            username=username, password=password, role_id="ROLE-ADMIN",
            department_id="", teacher_id="", must_change=False,
        )

    def change_password(self, user: User, current_password: str, new_password: str) -> None:
        if not passwords.verify_password(current_password or "", user.password_hash):
            raise ValidationError("Current password is incorrect.", "current_password")
        problem = passwords.validate_password(new_password or "", user.username)
        if problem:
            raise ValidationError(problem, "new_password")
        if passwords.verify_password(new_password or "", user.password_hash):
            raise ValidationError("New password must differ from the current one.", "new_password")
        self.store.users.upsert(user.updated(
            password_hash=passwords.hash_password(new_password),
            must_change_password=False,
        ))
        self.store.save("users")
        self._reload_maps()

    def reset_password(self, actor: User, user_id: str, new_password: str) -> None:
        """Admin-only reset: sets a temporary password and forces a change."""
        self.require_admin_actor(actor)
        if not self.can(actor, "reset_other_passwords"):
            raise ValidationError("You cannot reset other users' passwords.")
        target = self.store.users.get(user_id)
        if not target:
            raise ValidationError("That user no longer exists.")
        problem = passwords.validate_password(new_password or "", target.username)
        if problem:
            raise ValidationError(problem, "new_password")
        self.store.users.upsert(target.updated(
            password_hash=passwords.hash_password(new_password),
            must_change_password=True,
        ))
        self.store.save("users")
        self._reload_maps()

    # ------------------------------------------------------------ user admin
    def _create_user_record(self, *, username: str, password: str, role_id: str,
                            department_id: str, teacher_id: str,
                            must_change: bool) -> User:
        name = _required(username, "Username")
        if not name.replace("_", "").replace("-", "").replace(".", "").isalnum():
            raise ValidationError("Username may only contain letters, digits, '-', '_' and '.'",
                                  "username")
        if self._users.get(name.casefold()):
            raise ValidationError("That username is already taken.", "username")
        problem = passwords.validate_password(password or "", name)
        if problem:
            raise ValidationError(problem, "password")
        role = self.role(role_id)
        if not role:
            raise ValidationError("Pick a role.", "role_id")
        existing = self.store.users.all()
        user = User(
            user_id=self._next_id("U", (u.user_id for u in existing)),
            username=name,
            password_hash=passwords.hash_password(password),
            role_id=role_id,
            department_id=department_id,
            teacher_id=teacher_id,
            active=True,
            must_change_password=must_change,
            created_at=datetime.now().isoformat(timespec="seconds"),
        )
        self.store.users.upsert(user)
        self.store.save("users")
        self._reload_maps()
        return user

    def save_user(self, actor: User, payload: dict[str, str],
                  user_id: str | None = None) -> User:
        """Create or update a user. Admin-only via manage_users."""
        self.require_admin_actor(actor)
        role_id = _required(payload.get("role_id"), "Role")
        role = self.role(role_id)
        if not role:
            raise ValidationError("Pick a role.", "role_id")
        department_id = (payload.get("department_id") or "").strip()
        if role.base_dashboard in ("coordinator", "teacher", "student") and not department_id:
            department_id = self._dept_filter(None) or ""
        if department_id:
            department_id = self._require_department(department_id)
        teacher_id = (payload.get("teacher_id") or "").strip()
        if teacher_id and not self.teacher(teacher_id):
            raise ValidationError("Pick a teacher from the list.", "teacher_id")

        if user_id:
            current = self.store.users.get(user_id)
            if not current:
                raise ValidationError("That user no longer exists.")
            username = _required(payload.get("username"), "Username")
            clash = next((u for u in self.store.users.all()
                          if u.username.casefold() == username.casefold()
                          and u.user_id != user_id), None)
            if clash:
                raise ValidationError("That username is already taken.", "username")
            updated = current.updated(
                username=username, role_id=role_id, department_id=department_id,
                teacher_id=teacher_id,
            )
            # Guard: cannot demote the last active admin.
            if current.role_id == "ROLE-ADMIN" and role_id != "ROLE-ADMIN":
                self._ensure_not_last_admin(current)
            self.store.users.upsert(updated)
            self.store.save("users")
            self._reload_maps()
            return updated

        password = payload.get("password") or ""
        return self._create_user_record(
            username=payload.get("username", ""), password=password,
            role_id=role_id, department_id=department_id, teacher_id=teacher_id,
            must_change=True,
        )

    def set_user_active(self, actor: User, user_id: str, active: bool) -> None:
        self.require_admin_actor(actor)
        target = self.store.users.get(user_id)
        if not target:
            raise ValidationError("That user no longer exists.")
        if target.user_id == actor.user_id and not active:
            raise ValidationError("You cannot deactivate your own account.")
        if not active:
            self._ensure_not_last_admin(target)
        self.store.users.upsert(target.updated(active=active))
        self.store.save("users")
        self._reload_maps()

    def delete_user(self, actor: User, user_id: str) -> None:
        self.require_admin_actor(actor)
        target = self.store.users.get(user_id)
        if not target:
            raise ValidationError("That user no longer exists.")
        if target.user_id == actor.user_id:
            raise ValidationError("You cannot delete your own account.")
        self._ensure_not_last_admin(target)
        self.store.users.delete(user_id)
        self.store.save("users")
        self._reload_maps()

    def _ensure_not_last_admin(self, target: User) -> None:
        if target.role_id != "ROLE-ADMIN" or not target.active:
            return
        others = [u for u in self.store.users.all()
                  if u.user_id != target.user_id and u.active
                  and self.can(u, "manage_users")]
        if not others:
            raise ValidationError("Cannot remove the last active administrator.")

    # ------------------------------------------------------------ role admin
    def save_role(self, actor: User, payload: dict[str, str],
                  role_id: str | None = None) -> Role:
        """Create a custom role or edit permissions of a non-builtin role."""
        self.require_admin_actor(actor)
        if not self.can(actor, "manage_roles"):
            raise ValidationError("You cannot manage roles.")
        name = _required(payload.get("name"), "Role name")
        base = (payload.get("base_dashboard") or "").strip()
        if base not in config.DASHBOARDS:
            raise ValidationError("Pick a dashboard.", "base_dashboard")
        flags = payload.get("permissions") or ""
        chosen = {part.strip() for part in flags.split(";") if part.strip()}
        unknown = chosen - set(PERMISSIONS)
        if unknown:
            raise ValidationError(f"Unknown permission(s): {', '.join(sorted(unknown))}.")
        # Only Admin may grant admin-level powers.
        if chosen & {"manage_users", "reset_other_passwords", "manage_roles",
                     "manage_departments"} and not self.can(actor, "manage_users"):
            raise ValidationError("Only an administrator can grant admin permissions.")
        permissions = ";".join(p for p in PERMISSIONS if p in chosen)

        if role_id:
            current = self.role(role_id)
            if not current:
                raise ValidationError("That role no longer exists.")
            if current.is_builtin:
                raise ValidationError("Built-in roles cannot be edited.")
            if current.role_id == "ROLE-ADMIN":
                raise ValidationError("The Admin role cannot be edited.")
            role = current.updated(name=name, base_dashboard=base, permissions=permissions)
            self.store.roles.upsert(role)
        else:
            existing = self.store.roles.all()
            role = Role(
                role_id=self._next_id("ROLE", (r.role_id for r in existing)),
                name=name, base_dashboard=base, permissions=permissions,
                is_builtin=False,
            )
            self.store.roles.upsert(role)
        self.store.save("roles")
        self._reload_maps()
        return role

    def delete_role(self, actor: User, role_id: str) -> None:
        self.require_admin_actor(actor)
        if not self.can(actor, "manage_roles"):
            raise ValidationError("You cannot manage roles.")
        role = self.role(role_id)
        if not role:
            raise ValidationError("That role no longer exists.")
        if role.is_builtin:
            raise ValidationError("Built-in roles cannot be deleted.")
        in_use = [u for u in self.store.users.all() if u.role_id == role_id]
        if in_use:
            raise ValidationError(f"Cannot delete: {len(in_use)} user(s) still use this role.")
        self.store.roles.delete(role_id)
        self.store.save("roles")
        self._reload_maps()

    # ------------------------------------------------------- department admin
    def save_department(self, actor: User, payload: dict[str, str],
                        department_id: str | None = None) -> Department:
        self.require_admin_actor(actor)
        if not self.can(actor, "manage_departments"):
            raise ValidationError("You cannot manage departments.")
        code = _required(payload.get("code"), "Department code").upper()
        name = _required(payload.get("name"), "Department name")
        existing = self.store.departments.all()
        duplicate = next((d for d in existing
                          if d.code.casefold() == code.casefold()
                          and d.department_id != department_id), None)
        if duplicate:
            raise ValidationError(f"Department code '{code}' already exists.", "code")
        if department_id:
            current = self.department(department_id)
            if not current:
                raise ValidationError("That department no longer exists.")
            dept = current.updated(code=code, name=name)
        else:
            dept = Department(
                department_id=self._next_id("D", (d.department_id for d in existing)),
                code=code, name=name,
            )
        self.store.departments.upsert(dept)
        self.store.save("departments")
        self._reload_maps()
        return dept

    def set_department_active(self, actor: User, department_id: str, active: bool) -> None:
        self.require_admin_actor(actor)
        if not self.can(actor, "manage_departments"):
            raise ValidationError("You cannot manage departments.")
        dept = self.department(department_id)
        if not dept:
            raise ValidationError("That department no longer exists.")
        if not active:
            refs = (
                sum(1 for t in self.store.teachers.all() if t.department_id == department_id)
                + sum(1 for c in self.store.courses.all() if c.department_id == department_id)
                + sum(1 for u in self.store.users.all() if u.department_id == department_id)
            )
            if refs:
                raise ValidationError(
                    f"Cannot deactivate: {refs} record(s) still reference this department.")
        self.store.departments.upsert(dept.updated(active="Active" if active else "Inactive"))
        self.store.save("departments")
        self._reload_maps()

    # ---------------------------------------------------------------- id helpers
    @staticmethod
    def _next_id(prefix: str, existing: Iterable[str]) -> str:
        highest = 0
        for value in existing:
            tail = (value or "").split("-")[-1]
            if tail.isdigit():
                highest = max(highest, int(tail))
        return f"{prefix}-{highest + 1:03d}"

    # ------------------------------------------------------------------ teachers
    def save_teacher(self, payload: dict[str, str], teacher_id: str | None = None) -> Teacher:
        self._check("manage_routine")
        name = _required(payload.get("name"), "Teacher name")
        designation = _required(payload.get("designation"), "Designation")
        email = _required(payload.get("email"), "Email")
        phone = _required(payload.get("phone"), "Phone")
        department_id = self._require_department(payload.get("department_id"))

        if "@" not in email or email.startswith("@") or email.endswith("@"):
            raise ValidationError("Enter a valid email address.", "email")

        existing = self.store.teachers.all()
        duplicate = next(
            (t for t in existing if t.name.casefold() == name.casefold() and t.teacher_id != teacher_id),
            None,
        )
        if duplicate:
            raise ValidationError(f"A teacher named '{name}' already exists.", "name")

        if teacher_id:
            current = self.store.teachers.get(teacher_id)
            if not current:
                raise ValidationError("That teacher no longer exists.")
            teacher = current.updated(
                name=name, designation=designation, email=email, phone=phone,
                department_id=department_id,
            )
        else:
            teacher = Teacher(
                teacher_id=self._next_id("T", (t.teacher_id for t in existing)),
                name=name,
                designation=designation,
                email=email,
                phone=phone,
                department_id=department_id,
            )
        self.store.teachers.upsert(teacher)
        self.store.save("teachers")
        self._reload_maps()
        return teacher

    def delete_teacher(self, teacher_id: str) -> None:
        self._check("manage_routine")
        sessions = [s for s in self.store.sessions.all() if s.teacher_id == teacher_id]
        tests = [t for t in self.store.tests.all() if t.teacher_id == teacher_id]
        if sessions or tests:
            parts = []
            if sessions:
                parts.append(f"{len(sessions)} class{'es' if len(sessions) != 1 else ''}")
            if tests:
                parts.append(f"{len(tests)} test{'s' if len(tests) != 1 else ''}")
            raise ValidationError(
                f"Cannot delete: {' and '.join(parts)} still assigned to this teacher."
            )
        if not self.store.teachers.delete(teacher_id):
            raise ValidationError("That teacher no longer exists.")
        self.store.save("teachers")
        self._reload_maps()

    # --------------------------------------------------------------------- rooms
    def save_room(self, payload: dict[str, str], room_id: str | None = None) -> Room:
        self._check("manage_routine")
        code = _required(payload.get("room_code"), "Room code")
        room_type = _required(payload.get("room_type"), "Room type")
        if room_type not in config.ROOM_TYPES:
            raise ValidationError("Room type must be Classroom or Lab.", "room_type")
        capacity = _positive_int(payload.get("capacity"), "Capacity")
        building = _required(payload.get("building"), "Building")
        floor = _required(payload.get("floor"), "Floor")
        status = (payload.get("status") or "Active").strip() or "Active"
        if status not in config.ROOM_STATES:
            raise ValidationError("Status must be Active or Maintenance.", "status")

        existing = self.store.rooms.all()
        duplicate = next(
            (r for r in existing if r.room_code.casefold() == code.casefold() and r.room_id != room_id),
            None,
        )
        if duplicate:
            raise ValidationError(f"Room '{code}' already exists.", "room_code")

        if room_id:
            current = self.store.rooms.get(room_id)
            if not current:
                raise ValidationError("That room no longer exists.")
            room = current.updated(
                room_code=code, room_type=room_type, capacity=capacity,
                building=building, floor=floor, status=status,
            )
        else:
            room = Room(
                room_id=self._next_id("R", (r.room_id for r in existing)),
                room_code=code,
                room_type=room_type,
                capacity=capacity,
                building=building,
                floor=floor,
                status=status,
            )
        self.store.rooms.upsert(room)
        self.store.save("rooms")
        self._reload_maps()
        return room

    def delete_room(self, room_id: str) -> None:
        self._check("manage_routine")
        sessions = [s for s in self.store.sessions.all() if s.room_id == room_id]
        tests = [t for t in self.store.tests.all() if t.room_id == room_id]
        if sessions or tests:
            parts = []
            if sessions:
                parts.append(f"{len(sessions)} class{'es' if len(sessions) != 1 else ''}")
            if tests:
                parts.append(f"{len(tests)} test{'s' if len(tests) != 1 else ''}")
            raise ValidationError(
                f"Cannot delete: {' and '.join(parts)} are still booked in this room."
            )
        if not self.store.rooms.delete(room_id):
            raise ValidationError("That room no longer exists.")
        self.store.save("rooms")
        self._reload_maps()

    # ------------------------------------------------------------------- courses
    def save_course(self, payload: dict[str, str], code: str | None = None) -> Course:
        self._check("manage_routine")
        course_code = _required(payload.get("course_code"), "Course code").upper()
        title = _required(payload.get("title"), "Course title")
        credit = _credit_value(payload.get("credit"))
        semester = _required(payload.get("semester"), "Semester")
        department_id = self._require_department(payload.get("department_id"))

        existing = self.store.courses.all()
        if not code:
            duplicate = next((c for c in existing if c.course_code.upper() == course_code), None)
            if duplicate:
                raise ValidationError(f"Course '{course_code}' already exists.", "course_code")
            course = Course(course_code, title, credit, semester, department_id)
        else:
            current = self.store.courses.get(code)
            if not current:
                raise ValidationError("That course no longer exists.")
            if course_code != code:
                duplicate = next(
                    (c for c in existing if c.course_code.upper() == course_code), None
                )
                if duplicate:
                    raise ValidationError(f"Course '{course_code}' already exists.", "course_code")
                if any(s.course_code == code for s in self.store.sessions.all()):
                    raise ValidationError(
                        "Cannot change the code: classes are already scheduled for this course."
                    )
                if any(t.course_code == code for t in self.store.tests.all()):
                    raise ValidationError(
                        "Cannot change the code: tests are already scheduled for this course."
                    )
            course = current.updated(
                course_code=course_code, title=title, credit=credit,
                semester=semester, department_id=department_id,
            )
        self.store.courses.upsert(course)
        self.store.save("courses")
        self._reload_maps()
        return course

    def delete_course(self, code: str) -> None:
        self._check("manage_routine")
        sessions = [s for s in self.store.sessions.all() if s.course_code == code]
        tests = [t for t in self.store.tests.all() if t.course_code == code]
        if sessions or tests:
            parts = []
            if sessions:
                parts.append(f"{len(sessions)} class{'es' if len(sessions) != 1 else ''}")
            if tests:
                parts.append(f"{len(tests)} test{'s' if len(tests) != 1 else ''}")
            raise ValidationError(
                f"Cannot delete: {' and '.join(parts)} are still using this course."
            )
        if not self.store.courses.delete(code):
            raise ValidationError("That course no longer exists.")
        self.store.save("courses")
        self._reload_maps()

    # ------------------------------------------------------------------ schedule
    def save_session(self, payload: dict[str, str], session_id: str | None = None) -> Session:
        self._check("manage_routine")
        course_code = _required(payload.get("course_code"), "Course").upper()
        teacher_id = _required(payload.get("teacher_id"), "Teacher")
        room_id = _required(payload.get("room_id"), "Room")
        day = _required(payload.get("day"), "Day")
        section = _required(payload.get("section"), "Section").upper()
        semester = (payload.get("semester") or self.semester()).strip() or self.semester()

        if day not in DAYS:
            raise ValidationError("Classes run Sunday to Friday; Saturday is the off day.", "day")
        if section not in SECTIONS:
            raise ValidationError("Section must be A or B.", "section")
        if not self.course(course_code):
            raise ValidationError("Pick a course from the list.", "course_code")
        if not self.teacher(teacher_id):
            raise ValidationError("Pick a teacher from the list.", "teacher_id")
        room = self.room(room_id)
        if not room:
            raise ValidationError("Pick a room from the list.", "room_id")
        if room.status != "Active":
            raise ValidationError(f"{room.room_code} is under maintenance.", "room_id")

        start_time, end_time = self._slot_times(payload)
        self._ensure_session_slot_free(day, start_time, end_time, teacher_id, room_id, session_id)

        if session_id:
            current = self.store.sessions.get(session_id)
            if not current:
                raise ValidationError("That class no longer exists.")
            session = current.updated(
                course_code=course_code, teacher_id=teacher_id, room_id=room_id, day=day,
                start_time=start_time, end_time=end_time, section=section, semester=semester,
            )
        else:
            session = Session(
                session_id=self._next_id("S", (s.session_id for s in self.store.sessions.all())),
                course_code=course_code,
                teacher_id=teacher_id,
                room_id=room_id,
                day=day,
                start_time=start_time,
                end_time=end_time,
                section=section,
                semester=semester,
            )
        self.store.sessions.upsert(session)
        self.store.save("sessions")
        return session

    def _slot_times(self, payload: dict[str, str]) -> tuple[str, str]:
        raw_slot = (payload.get("slot") or "").strip()
        if raw_slot:
            try:
                start, end = [part.strip() for part in raw_slot.split("-", 1)]
            except ValueError as exc:
                raise ValidationError("Pick a time slot from the list.", "slot") from exc
        else:
            start = (payload.get("start_time") or "").strip()
            end = (payload.get("end_time") or "").strip()
        if parse_time(start) >= parse_time(end):
            raise ValidationError("Start time must be before end time.", "slot")
        return minutes_to_time(parse_time(start)), minutes_to_time(parse_time(end))

    def _ensure_session_slot_free(
        self,
        day: str,
        start_time: str,
        end_time: str,
        teacher_id: str,
        room_id: str,
        session_id: str | None,
    ) -> None:
        start, end = parse_time(start_time), parse_time(end_time)
        problems: list[str] = []
        for other in self.store.sessions.all():
            if session_id and other.session_id == session_id:
                continue
            if other.day != day:
                continue
            if not times_overlap(start, end, parse_time(other.start_time), parse_time(other.end_time)):
                continue
            if other.teacher_id == teacher_id:
                problems.append(
                    f"{self.teacher_name(teacher_id)} already teaches "
                    f"{other.course_code} ({other.section}) in this slot"
                )
            if other.room_id == room_id:
                problems.append(
                    f"{self.room_code(room_id)} is already booked for "
                    f"{other.course_code} ({other.section})"
                )
        if problems:
            raise ValidationError("; ".join(dict.fromkeys(problems)) + ".")

    def delete_session(self, session_id: str) -> None:
        self._check("manage_routine")
        if not self.store.sessions.delete(session_id):
            raise ValidationError("That class no longer exists.")
        self.store.save("sessions")

    def sessions_for_teacher(self, teacher_id: str) -> list[Session]:
        return [s for s in self.sessions if s.teacher_id == teacher_id]

    def sessions_for_section(self, section: str | None,
                             department_id: str | None = None) -> list[Session]:
        scoped = self.sessions_for_department(department_id)
        if not section or section == "All":
            return scoped
        return [s for s in scoped if s.section == section]

    def sessions_for_room(self, room_id: str) -> list[Session]:
        return [s for s in self.sessions if s.room_id == room_id]

    def week_grid(self, sessions: Sequence[Session]) -> dict[str, dict[int, list[Session]]]:
        """Group sessions by day and slot index for the timetable grid."""
        grid: dict[str, dict[int, list[Session]]] = {day: {i: [] for i in range(len(config.TIME_SLOTS))} for day in DAYS}
        for session in sessions:
            if session.day not in grid:
                continue
            slot = self.slot_index(session.start_time)
            if slot is None:
                continue
            grid[session.day][slot].append(session)
        return grid

    @staticmethod
    def slot_index(start_time: str) -> int | None:
        start = parse_time(start_time)
        for index, (slot_start, _) in enumerate(config.TIME_SLOTS):
            if parse_time(slot_start) == start:
                return index
        return None

    # -------------------------------------------------------------------- tests
    def save_test(self, payload: dict[str, str], test_id: str | None = None) -> ClassTest:
        self._check("manage_routine")
        course_code = _required(payload.get("course_code"), "Course").upper()
        teacher_id = _required(payload.get("teacher_id"), "Teacher")
        room_id = _required(payload.get("room_id"), "Room")
        test_type = _required(payload.get("test_type"), "Test type")
        section = _required(payload.get("section"), "Section").upper()
        notes = (payload.get("notes") or "").strip()
        semester = (payload.get("semester") or self.semester()).strip() or self.semester()

        raw_date = _required(payload.get("date"), "Date")
        test_date = parse_date(raw_date)
        if test_date.strftime("%A") in OFF_DAYS:
            raise ValidationError("Tests cannot be scheduled on Saturday.", "date")
        if not self.course(course_code):
            raise ValidationError("Pick a course from the list.", "course_code")
        if not self.teacher(teacher_id):
            raise ValidationError("Pick a teacher from the list.", "teacher_id")
        room = self.room(room_id)
        if not room:
            raise ValidationError("Pick a room from the list.", "room_id")
        if room.status != "Active":
            raise ValidationError(f"{room.room_code} is under maintenance.", "room_id")
        if test_type not in TEST_TYPES:
            raise ValidationError("Pick a test type from the list.", "test_type")
        if section not in SECTIONS:
            raise ValidationError("Section must be A or B.", "section")

        start = _required(payload.get("start_time"), "Start time")
        end = _required(payload.get("end_time"), "End time")
        if parse_time(start) >= parse_time(end):
            raise ValidationError("Start time must be before end time.", "start_time")
        self._ensure_test_slot_free(test_date, start, end, teacher_id, room_id, test_id)

        if test_id:
            current = self.store.tests.get(test_id)
            if not current:
                raise ValidationError("That test no longer exists.")
            test = current.updated(
                course_code=course_code, teacher_id=teacher_id, room_id=room_id,
                date=test_date.isoformat(), start_time=minutes_to_time(parse_time(start)),
                end_time=minutes_to_time(parse_time(end)), test_type=test_type,
                section=section, semester=semester, notes=notes,
            )
        else:
            test = ClassTest(
                test_id=self._next_id("CT", (t.test_id for t in self.store.tests.all())),
                course_code=course_code,
                teacher_id=teacher_id,
                room_id=room_id,
                date=test_date.isoformat(),
                start_time=minutes_to_time(parse_time(start)),
                end_time=minutes_to_time(parse_time(end)),
                test_type=test_type,
                section=section,
                semester=semester,
                notes=notes,
            )
        self.store.tests.upsert(test)
        self.store.save("tests")
        return test

    def _ensure_test_slot_free(
        self, test_date: date, start_time: str, end_time: str,
        teacher_id: str, room_id: str, test_id: str | None,
    ) -> None:
        start, end = parse_time(start_time), parse_time(end_time)
        problems: list[str] = []
        for other in self.store.tests.all():
            if test_id and other.test_id == test_id:
                continue
            if other.date != test_date.isoformat():
                continue
            if not times_overlap(start, end, parse_time(other.start_time), parse_time(other.end_time)):
                continue
            if other.room_id == room_id:
                problems.append(
                    f"{self.room_code(room_id)} already hosts {other.course_code} "
                    f"({format_time(other.start_time)}-{format_time(other.end_time)})"
                )
            if other.teacher_id == teacher_id:
                problems.append(
                    f"{self.teacher_name(teacher_id)} is already invigilating {other.course_code} "
                    f"({format_time(other.start_time)}-{format_time(other.end_time)})"
                )
        if problems:
            raise ValidationError("; ".join(dict.fromkeys(problems)) + ".")

    def delete_test(self, test_id: str) -> None:
        self._check("manage_routine")
        if not self.store.tests.delete(test_id):
            raise ValidationError("That test no longer exists.")
        self.store.save("tests")

    def tests_for_teacher(self, teacher_id: str) -> list[ClassTest]:
        return [t for t in self.tests if t.teacher_id == teacher_id]

    def upcoming_tests(self, limit: int = 5, today: date | None = None) -> list[ClassTest]:
        today = today or date.today()
        upcoming = [t for t in self.tests if parse_date(t.date) >= today]
        return upcoming[:limit]

    # -------------------------------------------------------------- room status
    def room_statuses(self, now: datetime | None = None) -> list[RoomStatus]:
        now = now or datetime.now()
        current_day = now.strftime("%A")
        now_minutes = now.hour * 60 + now.minute
        teaching_day = current_day in DAYS

        statuses: list[RoomStatus] = []
        for room in self.rooms:
            if room.status != "Active":
                statuses.append(RoomStatus(room=room, state="Maintenance", next_label="Room not in service"))
                continue

            todays = [
                s for s in self.sessions
                if s.room_id == room.room_id and s.day == current_day
            ] if teaching_day else []

            current = next(
                (s for s in todays
                 if parse_time(s.start_time) <= now_minutes < parse_time(s.end_time)),
                None,
            )
            remaining_today = [s for s in todays if parse_time(s.start_time) > now_minutes]
            next_session = remaining_today[0] if remaining_today else None

            if next_session:
                next_label = f"Today {format_time(next_session.start_time)} · {next_session.course_code}"
            else:
                upcoming = self._next_session_in_week(room.room_id, current_day, now_minutes)
                if upcoming:
                    session, when = upcoming
                    next_label = f"{config.DAY_SHORT.get(session.day, session.day)} " \
                                 f"{format_time(session.start_time)} · {session.course_code}"
                    next_session = session
                else:
                    next_label = "No classes scheduled"

            statuses.append(
                RoomStatus(
                    room=room,
                    state="Occupied" if current else "Available",
                    current=current,
                    next_session=next_session,
                    next_label=next_label,
                    classes_today=len(todays),
                )
            )
        return statuses

    def _next_session_in_week(
        self, room_id: str, current_day: str, now_minutes: int
    ) -> tuple[Session, str] | None:
        """Find the next class in this room, scanning forward through the week."""
        if current_day not in DAYS:
            order = list(DAYS)
        else:
            index = DAYS.index(current_day)
            order = list(DAYS[index:]) + list(DAYS[:index])
        for offset, day in enumerate(order):
            candidates = [
                s for s in self.sessions
                if s.room_id == room_id and s.day == day
                and (offset > 0 or parse_time(s.start_time) > now_minutes)
            ]
            if candidates:
                return candidates[0], day
        return None

    def time_context(self, now: datetime | None = None) -> dict[str, object]:
        now = now or datetime.now()
        day = now.strftime("%A")
        return {
            "now": now,
            "day": day,
            "teaching_day": day in DAYS,
            "time_label": now.strftime("%I:%M %p").lstrip("0"),
            "stamp": now.strftime("%d %b %Y · %I:%M %p").replace(" 0", " "),
        }


# --------------------------------------------------------------------------- helpers
def day_index(day: str) -> int:
    try:
        return DAYS.index(day)
    except ValueError:
        return len(DAYS)


def _required(value: str | None, label: str) -> str:
    text = (value or "").strip()
    if not text:
        raise ValidationError(f"{label} is required.")
    return text


def _positive_int(value: str | None, label: str) -> int:
    text = (value or "").strip()
    try:
        number = int(text)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{label} must be a whole number.", label.lower()) from exc
    if number <= 0:
        raise ValidationError(f"{label} must be greater than zero.", label.lower())
    return number


def _credit_value(value: str | None) -> float:
    text = (value or "").strip()
    try:
        number = float(text)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Credit must be a number such as 3 or 1.5.", "credit") from exc
    if not 0 < number <= 6:
        raise ValidationError("Credit must be between 0 and 6.", "credit")
    return number


def date_range_label(days: int = 7, start: date | None = None) -> str:
    start = start or date.today()
    end = start + timedelta(days=days - 1)
    return f"{start.strftime('%d %b')} – {end.strftime('%d %b %Y')}"
