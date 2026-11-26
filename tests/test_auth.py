"""Authentication, roles and permission tests."""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aub_routine import passwords  # noqa: E402
from aub_routine.services import RoutineService, ValidationError  # noqa: E402
from aub_routine.storage import DataStore  # noqa: E402


class AuthTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="aub_auth_"))
        self.store = DataStore(self.tmp)
        self.store.load()
        self.service = RoutineService(self.store)
        self.admin = self.service.setup_admin("root", "ZebraPass123")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestHashing(unittest.TestCase):
    def test_hash_format_and_roundtrip(self) -> None:
        stored = passwords.hash_password("S3cretPass9")
        self.assertTrue(stored.startswith("pbkdf2_sha256$600000$"))
        self.assertEqual(stored.split("$")[1], "600000")
        self.assertTrue(passwords.verify_password("S3cretPass9", stored))
        self.assertFalse(passwords.verify_password("wrong", stored))
        self.assertNotEqual(passwords.hash_password("S3cretPass9"), stored)  # salted

    def test_policy(self) -> None:
        self.assertIsNotNone(passwords.validate_password("short1", "u"))
        self.assertIsNotNone(passwords.validate_password("abcdefghij", "u"))  # no digit
        self.assertIsNotNone(passwords.validate_password("1234567890", "u"))  # no letter
        self.assertIsNotNone(passwords.validate_password("mypassword9", "mypassword"))
        self.assertIsNone(passwords.validate_password("goodPass123", "u"))


class TestLogin(AuthTestCase):
    def test_login_success_and_failure(self) -> None:
        user = self.service.login("root", "ZebraPass123")
        self.assertIsNotNone(user)
        self.assertEqual(user.username, "root")
        self.assertIsNone(self.service.login("root", "bad"))
        self.assertIsNone(self.service.login("nobody", "bad"))

    def test_throttle_after_five_failures(self) -> None:
        for _ in range(5):
            self.service.login("root", "bad")
        self.assertIsNone(self.service.login("root", "ZebraPass123"))

    def test_last_login_recorded(self) -> None:
        self.service.login("root", "ZebraPass123")
        stored = self.store.users.get(self.admin.user_id)
        self.assertTrue(stored.last_login_at)

    def test_needs_setup_until_admin_exists(self) -> None:
        fresh = DataStore(Path(tempfile.mkdtemp(prefix="aub_fresh_")))
        try:
            fresh.load()
            svc = RoutineService(fresh)
            self.assertTrue(svc.needs_setup())
        finally:
            shutil.rmtree(fresh.data_dir, ignore_errors=True)


class TestUserAdmin(AuthTestCase):
    def _make_user(self, username="teacher1", role="ROLE-TEACHER") -> object:
        return self.service.save_user(self.admin, {
            "username": username, "password": "TempPass123",
            "role_id": role, "department_id": "D-001", "teacher_id": "",
        })

    def test_create_user_requires_admin(self) -> None:
        teacher = self._make_user()
        student = self.service.store.users.get("teacher1")
        with self.assertRaises(ValidationError):
            self.service.save_user(student, {"username": "x", "password": "Y123456789",
                                             "role_id": "ROLE-STUDENT",
                                             "department_id": "D-001"})
        with self.assertRaises(ValidationError):
            self.service.save_user(None, {"username": "x", "password": "Y123456789",
                                          "role_id": "ROLE-STUDENT",
                                          "department_id": "D-001"})

    def test_username_unique_case_insensitive(self) -> None:
        self._make_user("Dup")
        with self.assertRaises(ValidationError):
            self._make_user("dup")

    def test_reset_requires_admin_and_sets_must_change(self) -> None:
        target = self._make_user()
        self.service.reset_password(self.admin, target.user_id, "NewTemp1234")
        stored = self.store.users.get(target.user_id)
        self.assertTrue(stored.must_change_password)
        self.assertTrue(passwords.verify_password("NewTemp1234", stored.password_hash))

        other = self._make_user("other", "ROLE-STUDENT")
        with self.assertRaises(ValidationError):
            self.service.reset_password(other, self.admin.user_id, "X123456789")

    def test_change_password_flow(self) -> None:
        target = self._make_user()
        self.service.change_password(target, "TempPass123", "BetterPass456")
        stored = self.store.users.get(target.user_id)
        self.assertFalse(stored.must_change_password)
        with self.assertRaises(ValidationError):
            self.service.change_password(stored, "wrong", "BetterPass457")

    def test_last_admin_guard(self) -> None:
        with self.assertRaises(ValidationError):
            self.service.set_user_active(self.admin, self.admin.user_id, False)
        with self.assertRaises(ValidationError):
            self.service.delete_user(self.admin, self.admin.user_id)
        # demote path
        with self.assertRaises(ValidationError):
            self.service.save_user(self.admin, {
                "username": "root", "role_id": "ROLE-STUDENT",
                "department_id": "D-001"}, self.admin.user_id)

    def test_user_serialization_hides_hash(self) -> None:
        data = self.admin.public_dict()
        self.assertNotIn("password_hash", data)
        self.assertNotIn("RootPass1234", str(data))
        self.assertNotIn("pbkdf2", str(data))

    def test_builtin_admin_role_immutable(self) -> None:
        with self.assertRaises(ValidationError):
            self.service.save_role(self.admin, {"name": "Hax", "base_dashboard": "admin",
                                                "permissions": ""}, "ROLE-ADMIN")

    def test_custom_role_lifecycle(self) -> None:
        role = self.service.save_role(self.admin, {
            "name": "Dept coordinator", "base_dashboard": "coordinator",
            "permissions": "view_routine;manage_routine"})
        self.assertFalse(role.is_builtin)
        with self.assertRaises(ValidationError):
            self.service.delete_role(self.admin, "ROLE-ADMIN")
        # role in use cannot be deleted
        self._make_user("cr", role.role_id)
        with self.assertRaises(ValidationError):
            self.service.delete_role(self.admin, role.role_id)


class TestPermissions(AuthTestCase):
    def test_non_admin_cannot_manage_routine_data(self) -> None:
        stu = self.service.save_user(self.admin, {
            "username": "stu", "password": "ZebraPass123",
            "role_id": "ROLE-STUDENT", "department_id": "D-001"})
        self.service.actor = stu
        with self.assertRaises(ValidationError):
            self.service.save_session({
                "course_code": "CSE 101", "teacher_id": "T-001", "room_id": "R-001",
                "day": "Sunday", "slot": "08:00-09:30", "section": "A"})
        with self.assertRaises(ValidationError):
            self.service.save_teacher({"name": "X", "designation": "Lecturer",
                                       "email": "x@x.com", "phone": "1",
                                       "department_id": "D-001"})
        self.service.actor = None

    def test_admin_can_manage_routine(self) -> None:
        self.service.actor = self.admin
        session = self.service.save_session({
            "course_code": "CSE 101", "teacher_id": "T-008", "room_id": "R-004",
            "day": "Friday", "slot": "08:00-09:30", "section": "B"})
        self.assertEqual(session.day, "Friday")


class TestDepartments(AuthTestCase):
    def test_department_crud_and_guard(self) -> None:
        dept = self.service.save_department(self.admin, {
            "code": "PHY", "name": "Department of Physics"})
        self.assertEqual(dept.code, "PHY")
        # referenced department cannot be deactivated
        with self.assertRaises(ValidationError):
            self.service.set_department_active(self.admin, "D-001", False)
        self.service.set_department_active(self.admin, dept.department_id, False)
        self.assertFalse(self.service.department(dept.department_id).is_active)
        # inactive dept rejected for new teachers
        with self.assertRaises(ValidationError):
            self.service.save_teacher({"name": "T", "designation": "Lecturer",
                                       "email": "t@t.com", "phone": "1",
                                       "department_id": dept.department_id})

    def test_coordinator_department_scoping(self) -> None:
        cse = self.service.courses_for_department("D-001")
        eee = self.service.courses_for_department("D-002")
        self.assertTrue(cse and eee)
        self.assertTrue(all(c.course_code.startswith("CSE") for c in cse))
        self.assertTrue(all(c.course_code.startswith("EEE") for c in eee))
        self.assertTrue(all(not s.course_code.startswith("EEE")
                            for s in self.service.sessions_for_department("D-001")))


class TestSectionsAndDays(AuthTestCase):
    def test_section_c_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            self.service.save_session({
                "course_code": "CSE 101", "teacher_id": "T-008", "room_id": "R-004",
                "day": "Sunday", "slot": "08:00-09:30", "section": "C"})
        self.assertEqual(ctx.exception.field_name, "section")

    def test_friday_accepted_saturday_rejected(self) -> None:
        session = self.service.save_session({
            "course_code": "CSE 101", "teacher_id": "T-008", "room_id": "R-004",
            "day": "Friday", "slot": "08:00-09:30", "section": "A"})
        self.assertEqual(session.day, "Friday")
        with self.assertRaises(ValidationError):
            self.service.save_session({
                "course_code": "CSE 101", "teacher_id": "T-007", "room_id": "R-003",
                "day": "Saturday", "slot": "08:00-09:30", "section": "A"})

    def test_friday_test_accepted_saturday_rejected(self) -> None:
        # 2026-12-04 is a Friday, 2026-12-05 a Saturday
        test = self.service.save_test({
            "course_code": "CSE 401", "teacher_id": "T-008", "room_id": "R-004",
            "date": "2026-12-04", "start_time": "10:00", "end_time": "11:00",
            "test_type": "Quiz", "section": "A", "semester": "Fall 2026"})
        self.assertEqual(test.date, "2026-12-04")
        with self.assertRaises(ValidationError):
            self.service.save_test({
                "course_code": "CSE 401", "teacher_id": "T-008", "room_id": "R-004",
                "date": "2026-12-05", "start_time": "10:00", "end_time": "11:00",
                "test_type": "Quiz", "section": "A", "semester": "Fall 2026"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
