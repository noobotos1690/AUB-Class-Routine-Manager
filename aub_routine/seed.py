"""Demo dataset used the first time the application starts.

The data is deliberately realistic (AUB course codes, Bangladeshi teacher
names, department rooms) and conflict-free: no teacher or room is double-booked
in the same day/slot. Two departments are seeded so multi-department scoping is
visible out of the box. Set ``AUB_DEMO_USERS=1`` to also seed demo login
accounts (random passwords written to ``demo_credentials.txt``).
"""

from __future__ import annotations

import os
import secrets
from datetime import date, timedelta

from . import passwords
from .config import DEFAULT_SEMESTER, TIME_SLOTS

_DEPARTMENTS = [
    # id, code, name
    ("D-001", "CSE", "Department of Computer Science & Engineering"),
    ("D-002", "EEE", "Department of Electrical & Electronic Engineering"),
]

_SEED_COURSES = [
    # code, title, credit, department_id
    ("CSE 101", "Introduction to Computer Science", 3.0, "D-001"),
    ("CSE 102", "Structured Programming Language", 3.0, "D-001"),
    ("CSE 201", "Data Structures", 3.0, "D-001"),
    ("CSE 203", "Object Oriented Programming", 3.0, "D-001"),
    ("CSE 301", "Database Management Systems", 3.0, "D-001"),
    ("CSE 303", "Operating Systems", 3.0, "D-001"),
    ("CSE 305", "Computer Networks", 3.0, "D-001"),
    ("CSE 307", "Software Engineering", 3.0, "D-001"),
    ("CSE 401", "Machine Learning", 3.0, "D-001"),
    ("CSE 403", "Compiler Design", 3.0, "D-001"),
    ("EEE 101", "Circuit Theory", 3.0, "D-002"),
    ("EEE 201", "Electronics", 3.0, "D-002"),
    ("EEE 301", "Signals and Systems", 3.0, "D-002"),
]

_SEED_TEACHERS = [
    # name, designation, email, phone, department_id
    ("Dr. Md. Rafiqul Islam", "Professor", "rafiqul.islam@aub.edu.bd", "01711-240 318", "D-001"),
    ("Dr. Shahida Akter", "Associate Professor", "shahida.akter@aub.edu.bd", "01812-556 904", "D-001"),
    ("Md. Tanvir Hasan", "Assistant Professor", "tanvir.hasan@aub.edu.bd", "01911-773 240", "D-001"),
    ("Farhana Yasmin", "Senior Lecturer", "farhana.yasmin@aub.edu.bd", "01611-908 452", "D-001"),
    ("Md. Arif Hossain", "Lecturer", "arif.hossain@aub.edu.bd", "01521-330 768", "D-001"),
    ("Nusrat Jahan", "Lecturer", "nusrat.jahan@aub.edu.bd", "01733-615 204", "D-001"),
    ("Dr. Kamrul Hasan", "Professor", "kamrul.hasan@aub.edu.bd", "01711-882 517", "D-002"),
    ("Sabrina Chowdhury", "Lecturer", "sabrina.chowdhury@aub.edu.bd", "01922-447 130", "D-002"),
]

_SEED_ROOMS = [
    # code, type, capacity, building, floor, status
    ("C-201", "Classroom", 45, "Main Building", "2nd Floor", "Active"),
    ("C-202", "Classroom", 45, "Main Building", "2nd Floor", "Active"),
    ("C-203", "Classroom", 40, "Main Building", "2nd Floor", "Active"),
    ("C-301", "Classroom", 50, "Main Building", "3rd Floor", "Active"),
    ("LAB-1", "Lab", 30, "IT Building", "1st Floor", "Active"),
    ("LAB-2", "Lab", 30, "IT Building", "1st Floor", "Active"),
    ("LAB-3", "Lab", 25, "IT Building", "2nd Floor", "Maintenance"),
]

# (day, slot index, course, teacher index, room index, section)
_SEED_GRID = [
    ("Sunday", 0, "CSE 201", 2, 0, "B"),
    ("Sunday", 1, "CSE 101", 3, 2, "A"),
    ("Sunday", 2, "CSE 305", 4, 3, "B"),
    ("Sunday", 3, "CSE 303", 1, 1, "B"),
    ("Sunday", 4, "CSE 403", 0, 3, "B"),
    ("Sunday", 5, "CSE 102", 5, 4, "A"),
    ("Monday", 0, "CSE 301", 0, 1, "B"),
    ("Monday", 1, "CSE 203", 2, 0, "B"),
    ("Monday", 2, "CSE 307", 6, 2, "B"),
    ("Monday", 2, "CSE 403", 0, 3, "B"),
    ("Monday", 3, "CSE 401", 6, 3, "B"),
    ("Monday", 4, "CSE 101", 3, 2, "A"),
    ("Monday", 5, "CSE 201", 2, 0, "B"),
    ("Tuesday", 0, "CSE 101", 3, 2, "A"),
    ("Tuesday", 1, "CSE 303", 1, 1, "B"),
    ("Tuesday", 1, "CSE 201", 2, 0, "B"),
    ("Tuesday", 2, "CSE 102", 5, 5, "A"),
    ("Tuesday", 3, "CSE 307", 6, 2, "B"),
    ("Tuesday", 4, "CSE 403", 0, 3, "B"),
    ("Tuesday", 5, "CSE 305", 4, 3, "B"),
    ("Wednesday", 0, "CSE 305", 4, 3, "B"),
    ("Wednesday", 1, "CSE 102", 5, 4, "A"),
    ("Wednesday", 2, "CSE 401", 6, 0, "B"),
    ("Wednesday", 3, "CSE 203", 2, 0, "B"),
    ("Wednesday", 3, "CSE 101", 3, 3, "A"),
    ("Wednesday", 4, "CSE 307", 6, 2, "B"),
    ("Wednesday", 5, "CSE 301", 0, 1, "B"),
    ("Thursday", 0, "CSE 203", 2, 5, "B"),
    ("Thursday", 1, "CSE 301", 0, 1, "B"),
    ("Thursday", 2, "CSE 101", 3, 2, "A"),
    ("Thursday", 3, "CSE 305", 4, 4, "B"),
    ("Thursday", 4, "CSE 401", 6, 5, "B"),
    ("Thursday", 5, "CSE 403", 0, 3, "B"),
    # Friday — regular teaching day; EEE courses share the grid.
    ("Friday", 0, "EEE 101", 6, 0, "B"),
    ("Friday", 1, "EEE 201", 7, 2, "A"),
    ("Friday", 2, "EEE 301", 6, 1, "B"),
    ("Friday", 3, "CSE 102", 5, 4, "A"),
    ("Friday", 4, "CSE 307", 1, 2, "B"),
    ("Friday", 5, "CSE 401", 6, 3, "B"),
]


def _upcoming_sunday(today: date | None = None) -> date:
    today = today or date.today()
    delta = (6 - today.weekday()) % 7  # Monday=0 ... Sunday=6
    return today + timedelta(days=delta)


def _seed_tests() -> list[dict[str, str]]:
    base = _upcoming_sunday()
    plans = [
        # offset, course, teacher idx, room idx, start, end, type, section, notes
        (0, "CSE 201", 2, 0, "10:00", "11:00", "Class Test", "B", "Chapter 1-4: Arrays, linked lists, stacks"),
        (0, "CSE 301", 0, 1, "14:00", "14:45", "Quiz", "B", "SQL joins and normalization"),
        (1, "CSE 305", 4, 4, "11:30", "12:30", "Class Test", "B", "OSI model and subnetting"),
        (2, "CSE 101", 3, 2, "09:00", "10:00", "Class Test", "A", "Number systems and logic gates"),
        (3, "CSE 307", 1, 2, "15:00", "16:30", "Midterm", "B", "Requirement engineering + UML"),
        (4, "EEE 201", 7, 2, "10:00", "11:00", "Class Test", "A", "Diode and transistor circuits"),
    ]
    rows = []
    for index, (offset, course, teacher, room, start, end, kind, section, notes) in enumerate(plans, start=1):
        rows.append(
            {
                "test_id": f"CT-{index:03d}",
                "course_code": course,
                "teacher_id": f"T-{teacher + 1:03d}",
                "room_id": f"R-{room + 1:03d}",
                "date": (base + timedelta(days=offset)).isoformat(),
                "start_time": start,
                "end_time": end,
                "test_type": kind,
                "section": section,
                "semester": DEFAULT_SEMESTER,
                "notes": notes,
            }
        )
    return rows


def _seed_demo_users() -> list[dict[str, str]]:
    """Optional demo accounts (``AUB_DEMO_USERS=1``). Passwords are random and
    written to ``demo_credentials.txt`` inside the data directory — never a
    shipped default."""
    if os.environ.get("AUB_DEMO_USERS", "").strip() not in ("1", "true", "yes"):
        return []
    specs = [
        ("admin", "ROLE-ADMIN", "", "", "Admin"),
        ("coordinator", "ROLE-COORD", "D-001", "", "Coordinator"),
        ("teacher", "ROLE-TEACHER", "D-001", "T-003", "Teacher"),
        ("student", "ROLE-STUDENT", "D-001", "", "Student"),
    ]
    rows = []
    lines = ["AUB Routine demo credentials (delete this file after first login)", ""]
    now = date.today().isoformat()
    for index, (username, role_id, dept, teacher, _label) in enumerate(specs, start=1):
        password = passwords.generate_password()
        lines.append(f"{username}: {password}")
        rows.append(
            {
                "user_id": f"U-{index:03d}",
                "username": username,
                "password_hash": passwords.hash_password(password),
                "role_id": role_id,
                "department_id": dept,
                "teacher_id": teacher,
                "active": "true",
                "must_change_password": "true",
                "created_at": now,
                "last_login_at": "",
            }
        )
    try:
        from . import config
        (config.data_dir() / "demo_credentials.txt").write_text("\n".join(lines) + "\n",
                                                               encoding="utf-8")
    except OSError:
        pass
    return rows


def build_seed() -> dict[str, list[dict[str, str]]]:
    """Return the full first-run dataset keyed by table name."""
    departments = [
        {"department_id": dept_id, "code": code, "name": name, "active": "Active"}
        for dept_id, code, name in _DEPARTMENTS
    ]
    teachers = [
        {
            "teacher_id": f"T-{i:03d}",
            "name": name,
            "designation": designation,
            "email": email,
            "phone": phone,
            "department_id": dept,
        }
        for i, (name, designation, email, phone, dept) in enumerate(_SEED_TEACHERS, start=1)
    ]
    rooms = [
        {
            "room_id": f"R-{i:03d}",
            "room_code": code,
            "room_type": kind,
            "capacity": str(capacity),
            "building": building,
            "floor": floor,
            "status": status,
        }
        for i, (code, kind, capacity, building, floor, status) in enumerate(_SEED_ROOMS, start=1)
    ]
    courses = [
        {
            "course_code": code,
            "title": title,
            "credit": f"{credit:g}",
            "semester": DEFAULT_SEMESTER,
            "department_id": dept,
        }
        for code, title, credit, dept in _SEED_COURSES
    ]
    sessions = []
    for i, (day, slot, course, teacher, room, section) in enumerate(_SEED_GRID, start=1):
        start, end = TIME_SLOTS[slot]
        sessions.append(
            {
                "session_id": f"S-{i:03d}",
                "course_code": course,
                "teacher_id": f"T-{teacher + 1:03d}",
                "room_id": f"R-{room + 1:03d}",
                "day": day,
                "start_time": start,
                "end_time": end,
                "section": section,
                "semester": DEFAULT_SEMESTER,
            }
        )
    return {
        "departments": departments,
        "teachers": teachers,
        "rooms": rooms,
        "courses": courses,
        "sessions": sessions,
        "tests": _seed_tests(),
        "users": _seed_demo_users(),
    }
