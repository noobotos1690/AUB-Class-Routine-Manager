"""Core tests for CSV persistence, business rules and PDF export.

Run with:  .venv\\Scripts\\python.exe -m unittest discover -s tests -v
"""

from __future__ import annotations

import csv
import shutil
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aub_routine import config  # noqa: E402
from aub_routine.pdf_export import build_class_routine, build_test_routine  # noqa: E402
from aub_routine.services import (RoutineService, ValidationError, format_time,  # noqa: E402
                                  parse_time, times_overlap)
from aub_routine.storage import DataStore  # noqa: E402


class StoreTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="aub_test_"))
        self.store = DataStore(self.tmp)
        self.store.load()
        self.service = RoutineService(self.store)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestStorage(StoreTestCase):
    def test_first_run_seeds_all_tables(self) -> None:
        self.assertEqual(len(self.store.teachers.all()), 8)
        self.assertEqual(len(self.store.rooms.all()), 7)
        self.assertEqual(len(self.store.courses.all()), 13)
        self.assertEqual(len(self.store.sessions.all()), 39)
        self.assertEqual(len(self.store.tests.all()), 6)
        for name in config.CSV_FILES.values():
            self.assertTrue((self.tmp / name).exists(), name)

    def test_round_trip_preserves_unicode_and_commas(self) -> None:
        teacher = self.store.teachers.all()[0].updated(name="Md. Rafiqul, Jr.", phone="+880 17")
        self.store.teachers.upsert(teacher)
        self.store.save("teachers")

        reloaded = DataStore(self.tmp)
        reloaded.load()
        fetched = reloaded.teachers.get(teacher.teacher_id)
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched.name, "Md. Rafiqul, Jr.")
        self.assertEqual(fetched.phone, "+880 17")

    def test_malformed_row_is_skipped_with_an_issue(self) -> None:
        path = self.tmp / config.CSV_FILES["rooms"]
        with path.open("a", encoding="utf-8", newline="") as handle:
            handle.write("R-999,BROKEN,Lab,not-a-number,Main,1st,Active\n")
            handle.write("R-100,GOOD,Lab,30,Main,1st,Active\n")
        reloaded = DataStore(self.tmp)
        issues = reloaded.load()
        self.assertIsNotNone(reloaded.rooms.get("R-100"))
        self.assertIsNone(reloaded.rooms.get("R-999"))
        self.assertTrue(any("skipped row" in issue.message for issue in issues))

    def test_duplicate_ids_are_ignored(self) -> None:
        path = self.tmp / config.CSV_FILES["teachers"]
        with path.open("a", encoding="utf-8", newline="") as handle:
            handle.write("T-001,Duplicate Person,Lecturer,dup@aub.edu.bd,017, CSE\n")
        reloaded = DataStore(self.tmp)
        issues = reloaded.load()
        self.assertEqual(len(reloaded.teachers.all()), 8)
        self.assertTrue(any("duplicate id" in issue.message for issue in issues))

    def test_saves_are_atomic_and_readable_with_csv_module(self) -> None:
        self.store.save_all()
        with (self.tmp / config.CSV_FILES["sessions"]).open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 39)
        self.assertIn("session_id", rows[0])
        self.assertFalse((self.tmp / "schedules.csv.tmp").exists())


class TestTimeHelpers(unittest.TestCase):
    def test_parse_and_format(self) -> None:
        self.assertEqual(parse_time("08:00"), 480)
        self.assertEqual(format_time("08:00"), "08:00 AM")
        self.assertEqual(format_time("13:30"), "01:30 PM")
        self.assertEqual(format_time("00:15"), "12:15 AM")

    def test_overlap_boundaries(self) -> None:
        self.assertTrue(times_overlap(480, 570, 540, 630))
        self.assertFalse(times_overlap(480, 570, 570, 660))

    def test_invalid_time(self) -> None:
        with self.assertRaises(ValidationError):
            parse_time("25:99")


class TestTeacherRules(StoreTestCase):
    def test_add_teacher_generates_sequential_id(self) -> None:
        teacher = self.service.save_teacher({
            "name": "Ayesha Rahman", "designation": "Lecturer",
            "email": "ayesha@aub.edu.bd", "phone": "01700-000000", "department_id": "D-001",
        })
        self.assertEqual(teacher.teacher_id, "T-009")
        self.assertEqual(self.service.teacher_name("T-009"), "Ayesha Rahman")

    def test_teacher_requires_fields(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            self.service.save_teacher({"name": "", "designation": "Lecturer",
                                       "email": "", "phone": "", "department_id": "D-001"})
        self.assertIn("required", str(ctx.exception).lower())

    def test_teacher_email_is_validated(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            self.service.save_teacher({"name": "Test Person", "designation": "Lecturer",
                                       "email": "not-an-email", "phone": "017",
                                       "department_id": "D-001"})
        self.assertEqual(ctx.exception.field_name, "email")

    def test_duplicate_teacher_name_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            self.service.save_teacher({
                "name": "Dr. Md. Rafiqul Islam", "designation": "Professor",
                "email": "other@aub.edu.bd", "phone": "01700", "department_id": "D-001",
            })

    def test_delete_teacher_with_classes_is_blocked(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            self.service.delete_teacher("T-001")
        self.assertIn("Cannot delete", str(ctx.exception))


class TestRoomRules(StoreTestCase):
    def test_add_room(self) -> None:
        room = self.service.save_room({
            "room_code": "C-204", "room_type": "Classroom", "capacity": "42",
            "building": "Main Building", "floor": "2nd Floor", "status": "Active",
        })
        self.assertEqual(room.room_id, "R-008")
        self.assertEqual(room.capacity, 42)

    def test_capacity_must_be_positive(self) -> None:
        with self.assertRaises(ValidationError):
            self.service.save_room({
                "room_code": "C-999", "room_type": "Classroom", "capacity": "0",
                "building": "Main", "floor": "1st", "status": "Active",
            })

    def test_maintenance_room_cannot_be_scheduled(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            self.service.save_session({
                "course_code": "CSE 101", "teacher_id": "T-001", "room_id": "R-007",
                "day": "Sunday", "slot": "08:00-09:30", "section": "A",
            })
        self.assertIn("maintenance", str(ctx.exception).lower())

    def test_delete_room_in_use_is_blocked(self) -> None:
        with self.assertRaises(ValidationError):
            self.service.delete_room("R-001")


class TestScheduling(StoreTestCase):
    def test_new_class_is_persisted(self) -> None:
        session = self.service.save_session({
            "course_code": "CSE 401", "teacher_id": "T-008", "room_id": "R-002",
            "day": "Sunday", "slot": "08:00-09:30", "section": "A",
        })
        self.assertEqual(session.session_id, "S-040")
        reloaded = DataStore(self.tmp)
        reloaded.load()
        self.assertIsNotNone(reloaded.sessions.get(session.session_id))

    def test_teacher_conflict_is_rejected(self) -> None:
        # Sunday 08:00 - T-003 teaches CSE 201 in C-201 already.
        with self.assertRaises(ValidationError) as ctx:
            self.service.save_session({
                "course_code": "CSE 401", "teacher_id": "T-003", "room_id": "R-004",
                "day": "Sunday", "slot": "08:00-09:30", "section": "A",
            })
        self.assertIn("already teaches", str(ctx.exception))

    def test_room_conflict_is_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            self.service.save_session({
                "course_code": "CSE 401", "teacher_id": "T-008", "room_id": "R-001",
                "day": "Sunday", "slot": "08:00-09:30", "section": "A",
            })
        self.assertIn("already booked", str(ctx.exception))

    def test_parallel_section_in_other_room_is_allowed(self) -> None:
        session = self.service.save_session({
            "course_code": "CSE 401", "teacher_id": "T-008", "room_id": "R-004",
            "day": "Sunday", "slot": "08:00-09:30", "section": "A",
        })
        self.assertEqual(session.day, "Sunday")

    def test_day_must_be_teaching_day(self) -> None:
        with self.assertRaises(ValidationError):
            self.service.save_session({
                "course_code": "CSE 101", "teacher_id": "T-001", "room_id": "R-001",
                "day": "Saturday", "slot": "08:00-09:30", "section": "A",
            })

    def test_edit_moves_a_class(self) -> None:
        session = next(s for s in self.service.sessions if s.session_id == "S-001")
        updated = self.service.save_session({
            "course_code": session.course_code, "teacher_id": session.teacher_id,
            "room_id": session.room_id, "day": "Monday", "start_time": "08:00",
            "end_time": "09:30", "section": session.section, "semester": session.semester,
        }, session.session_id)
        self.assertEqual(updated.day, "Monday")
        self.assertEqual(len(self.service.sessions), 39)

    def test_delete_session(self) -> None:
        self.service.delete_session("S-001")
        self.assertIsNone(self.store.sessions.get("S-001"))
        self.assertEqual(len(self.service.sessions), 38)


class TestTests(StoreTestCase):
    def _payload(self, **overrides):
        payload = {
            "course_code": "CSE 401", "teacher_id": "T-008", "room_id": "R-004",
            "date": "2026-12-06", "start_time": "10:00", "end_time": "11:00",
            "test_type": "Class Test", "section": "A", "semester": "Fall 2026",
            "notes": "Chapter 1",
        }
        payload.update(overrides)
        return payload

    def test_add_test(self) -> None:
        test = self.service.save_test(self._payload())
        self.assertEqual(test.test_id, "CT-007")
        self.assertEqual(test.date, "2026-12-06")

    def test_weekend_test_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            self.service.save_test(self._payload(date="2026-12-05"))  # Saturday
        self.assertEqual(ctx.exception.field_name, "date")

    def test_room_clash_on_same_date_rejected(self) -> None:
        self.service.save_test(self._payload())
        with self.assertRaises(ValidationError):
            self.service.save_test(self._payload(teacher_id="T-007"))

    def test_end_before_start_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            self.service.save_test(self._payload(start_time="11:00", end_time="10:00"))

    def test_teacher_sees_only_own_tests(self) -> None:
        mine = self.service.tests_for_teacher("T-008")
        self.assertTrue(all(test.teacher_id == "T-008" for test in mine))
        self.assertGreaterEqual(len(mine), 1)


class TestRoomStatus(StoreTestCase):
    def test_room_is_occupied_during_class(self) -> None:
        statuses = self.service.room_statuses(datetime(2026, 11, 4, 12, 0))  # Wed 12:00
        by_code = {status.room.room_code: status for status in statuses}
        self.assertEqual(by_code["C-201"].state, "Occupied")
        self.assertEqual(by_code["C-201"].current.course_code, "CSE 401")
        self.assertEqual(by_code["LAB-3"].state, "Maintenance")

    def test_room_available_after_hours(self) -> None:
        statuses = self.service.room_statuses(datetime(2026, 11, 4, 21, 0))
        by_code = {status.room.room_code: status for status in statuses}
        self.assertEqual(by_code["C-202"].state, "Available")
        self.assertIn("Thu", by_code["C-202"].next_label)

    def test_weekend_is_available(self) -> None:
        statuses = self.service.room_statuses(datetime(2026, 11, 7, 10, 0))  # Saturday
        self.assertTrue(all(status.state in ("Available", "Maintenance") for status in statuses))


class TestPdf(StoreTestCase):
    def test_class_routine_pdf(self) -> None:
        out = self.tmp / "pdfs"
        result = build_class_routine(self.service, section="A", output_dir=out)
        self.assertTrue(result.path.exists())
        self.assertGreater(result.path.stat().st_size, 3000)
        self.assertEqual(result.kind, "Class Routine")
        self.assertIn("Section_A", result.path.name)

    def test_test_routine_pdf(self) -> None:
        out = self.tmp / "pdfs"
        result = build_test_routine(self.service, output_dir=out)
        self.assertTrue(result.path.exists())
        self.assertGreater(result.path.stat().st_size, 3000)
        self.assertIn("Test_Routine", result.path.name)

    def test_pdf_text_contains_course_codes(self) -> None:
        try:
            import pymupdf
        except ImportError:  # pragma: no cover - optional dev dependency
            self.skipTest("pymupdf not installed")
        result = build_class_routine(self.service, section="A", output_dir=self.tmp / "pdfs")
        document = pymupdf.open(result.path)
        text = "".join(page.get_text() for page in document)
        self.assertIn("CSE 101", text)
        self.assertIn("Asian University of Bangladesh", text)
        self.assertIn("Section A", text)

    def test_export_scope_filters_section(self) -> None:
        out = self.tmp / "pdfs"
        result = build_test_routine(self.service, section="B", output_dir=out)
        self.assertIn("Section_B", result.path.name)
        self.assertEqual(result.count, 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
