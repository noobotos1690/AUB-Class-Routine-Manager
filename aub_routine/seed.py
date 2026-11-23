"""Demo dataset used the first time the application starts.

The data is deliberately realistic (AUB CSE course codes, Bangladeshi teacher
names, department rooms) and conflict-free: no teacher or room is double-booked
in the same day/slot.
"""

from __future__ import annotations

from datetime import date, timedelta

from .config import TIME_SLOTS

_SEED_COURSES = [
    # code, title, credit
    ("CSE 101", "Introduction to Computer Science", 3.0),
    ("CSE 102", "Structured Programming Language", 3.0),
    ("CSE 201", "Data Structures", 3.0),
    ("CSE 203", "Object Oriented Programming", 3.0),
    ("CSE 301", "Database Management Systems", 3.0),
    ("CSE 303", "Operating Systems", 3.0),
    ("CSE 305", "Computer Networks", 3.0),
    ("CSE 307", "Software Engineering", 3.0),
    ("CSE 401", "Machine Learning", 3.0),
    ("CSE 403", "Compiler Design", 3.0),
]

_SEED_TEACHERS = [
    ("Dr. Md. Rafiqul Islam", "Professor", "rafiqul.islam@aub.edu.bd", "01711-240 318"),
    ("Dr. Shahida Akter", "Associate Professor", "shahida.akter@aub.edu.bd", "01812-556 904"),
    ("Md. Tanvir Hasan", "Assistant Professor", "tanvir.hasan@aub.edu.bd", "01911-773 240"),
    ("Farhana Yasmin", "Senior Lecturer", "farhana.yasmin@aub.edu.bd", "01611-908 452"),
    ("Md. Arif Hossain", "Lecturer", "arif.hossain@aub.edu.bd", "01521-330 768"),
    ("Nusrat Jahan", "Lecturer", "nusrat.jahan@aub.edu.bd", "01733-615 204"),
    ("Dr. Kamrul Hasan", "Professor", "kamrul.hasan@aub.edu.bd", "01711-882 517"),
    ("Sabrina Chowdhury", "Lecturer", "sabrina.chowdhury@aub.edu.bd", "01922-447 130"),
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
    ("Sunday", 2, "CSE 305", 4, 3, "C"),
    ("Sunday", 3, "CSE 303", 1, 1, "C"),
    ("Sunday", 4, "CSE 403", 7, 3, "C"),
    ("Sunday", 5, "CSE 102", 5, 4, "A"),
    ("Monday", 0, "CSE 301", 0, 1, "C"),
    ("Monday", 1, "CSE 203", 2, 0, "B"),
    ("Monday", 2, "CSE 307", 6, 2, "B"),
    ("Monday", 2, "CSE 403", 7, 3, "C"),
    ("Monday", 3, "CSE 401", 6, 3, "C"),
    ("Monday", 4, "CSE 101", 3, 2, "A"),
    ("Monday", 5, "CSE 201", 2, 0, "B"),
    ("Tuesday", 0, "CSE 101", 3, 2, "A"),
    ("Tuesday", 1, "CSE 303", 1, 1, "C"),
    ("Tuesday", 1, "CSE 201", 2, 0, "B"),
    ("Tuesday", 2, "CSE 102", 5, 5, "A"),
    ("Tuesday", 3, "CSE 307", 6, 2, "B"),
    ("Tuesday", 4, "CSE 403", 7, 3, "C"),
    ("Tuesday", 5, "CSE 305", 4, 3, "C"),
    ("Wednesday", 0, "CSE 305", 4, 3, "C"),
    ("Wednesday", 1, "CSE 102", 5, 4, "A"),
    ("Wednesday", 2, "CSE 401", 6, 0, "C"),
    ("Wednesday", 3, "CSE 203", 2, 0, "B"),
    ("Wednesday", 3, "CSE 101", 3, 3, "A"),
    ("Wednesday", 4, "CSE 307", 6, 2, "B"),
    ("Wednesday", 5, "CSE 301", 0, 1, "C"),
    ("Thursday", 0, "CSE 203", 2, 5, "B"),
    ("Thursday", 1, "CSE 301", 0, 1, "C"),
    ("Thursday", 2, "CSE 101", 3, 2, "A"),
    ("Thursday", 3, "CSE 305", 4, 4, "C"),
    ("Thursday", 4, "CSE 401", 6, 5, "C"),
    ("Thursday", 5, "CSE 403", 7, 3, "C"),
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
        (0, "CSE 301", 0, 1, "14:00", "14:45", "Quiz", "C", "SQL joins and normalization"),
        (1, "CSE 305", 4, 4, "11:30", "12:30", "Class Test", "C", "OSI model and subnetting"),
        (2, "CSE 101", 3, 2, "09:00", "10:00", "Class Test", "A", "Number systems and logic gates"),
        (3, "CSE 307", 6, 2, "15:00", "16:30", "Midterm", "B", "Requirement engineering + UML"),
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
                "semester": "Fall 2026",
                "notes": notes,
            }
        )
    return rows


def build_seed() -> dict[str, list[dict[str, str]]]:
    """Return the full first-run dataset keyed by table name."""
    from .config import DEFAULT_SEMESTER

    teachers = [
        {
            "teacher_id": f"T-{i:03d}",
            "name": name,
            "designation": designation,
            "email": email,
            "phone": phone,
            "department": "CSE",
        }
        for i, (name, designation, email, phone) in enumerate(_SEED_TEACHERS, start=1)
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
            "department": "CSE",
        }
        for code, title, credit in _SEED_COURSES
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
        "teachers": teachers,
        "rooms": rooms,
        "courses": courses,
        "sessions": sessions,
        "tests": _seed_tests(),
    }
