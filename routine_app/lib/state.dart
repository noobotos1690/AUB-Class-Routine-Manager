import 'package:flutter/foundation.dart';

import 'package:flutter/material.dart' show ThemeMode;

import 'data/auth.dart';
import 'data/database.dart';
import 'data/models.dart';

enum Role { student, teacher, coordinator, admin }

extension RoleLabel on Role {
  String get label => switch (this) {
        Role.student => 'Student',
        Role.teacher => 'Teacher',
        Role.coordinator => 'Coordinator',
        Role.admin => 'Admin',
      };
}

/// Owns the in-memory copy of the SQLite data and all business rules.
/// Lists stay small (a department timetable), so a full reload after each write is
/// simpler and safer than incremental patching.
class RoutineState extends ChangeNotifier {
  final AppDatabase _db = AppDatabase.instance;

  bool loading = true;
  Role role = Role.student;
  AppUser? currentUser;
  ThemeMode themeMode = ThemeMode.system;
  String section = 'A';
  String selectedDay = 'Sunday';
  String? teacherId;
  String? databasePath;

  List<Teacher> teachers = <Teacher>[];
  List<Room> rooms = <Room>[];
  List<Course> courses = <Course>[];
  List<Session> sessions = <Session>[];
  List<ClassTest> tests = <ClassTest>[];

  Future<void> init() async {
    final saved = await _db.setting('theme_mode');
    themeMode = switch (saved) {
      'light' => ThemeMode.light,
      'dark' => ThemeMode.dark,
      _ => ThemeMode.system,
    };
    await reload();
    databasePath = await _db.databasePath();
    notifyListeners();
  }

  // -- auth ---------------------------------------------------------------

  Future<String?> login(String username, String password) async {
    final user = await _db.userByName(username);
    if (user == null || !user.active || !verifyPassword(password, user.passwordHash)) {
      return 'Invalid username or password.';
    }
    await _db.touchLogin(user.id);
    currentUser = user;
    role = _roleFor(user.role);
    if (user.teacherId != null) teacherId = user.teacherId;
    notifyListeners();
    return null;
  }

  Future<void> logout() async {
    currentUser = null;
    notifyListeners();
  }

  Future<String?> changePassword(
      AppUser user, String current, String next, String confirm) async {
    if (!verifyPassword(current, user.passwordHash)) return 'Current password is incorrect.';
    if (next.length < 10 ||
        !RegExp(r'[A-Za-z]').hasMatch(next) ||
        !RegExp(r'\d').hasMatch(next)) {
      return 'Password must be at least 10 characters with a letter and a digit.';
    }
    if (next.toLowerCase().contains(user.username.toLowerCase())) {
      return 'Password must not contain the username.';
    }
    if (next != confirm) return 'Passwords do not match.';
    await _db.changePassword(user.id, hashPassword(next));
    currentUser = await _db.userByName(user.username);
    notifyListeners();
    return null;
  }

  /// Admin and coordinator share the manage dashboards.
  bool get isManager => role == Role.coordinator || role == Role.admin;

  Role _roleFor(String role) => switch (role) {
        'teacher' => Role.teacher,
        'coordinator' => Role.coordinator,
        'admin' => Role.admin,
        _ => Role.student,
      };

  // -- theme ---------------------------------------------------------------

  void cycleTheme() {
    themeMode = switch (themeMode) {
      ThemeMode.light => ThemeMode.dark,
      ThemeMode.dark => ThemeMode.system,
      ThemeMode.system => ThemeMode.light,
    };
    _db.setSetting('theme_mode', switch (themeMode) {
      ThemeMode.light => 'light',
      ThemeMode.dark => 'dark',
      _ => 'system',
    });
    notifyListeners();
  }

  String get themeLabel => switch (themeMode) {
        ThemeMode.light => 'Light',
        ThemeMode.dark => 'Dark',
        _ => 'System',
      };

  Future<void> reload() async {
    teachers = await _db.teachers();
    rooms = await _db.rooms();
    courses = await _db.courses();
    sessions = await _db.sessions();
    tests = await _db.tests();
    teacherId ??= teachers.isEmpty ? null : teachers.first.id;
    loading = false;
    notifyListeners();
  }

  // -- lookups ------------------------------------------------------------

  Teacher? teacher(String id) {
    for (final entry in teachers) {
      if (entry.id == id) return entry;
    }
    return null;
  }

  Room? room(String id) {
    for (final entry in rooms) {
      if (entry.id == id) return entry;
    }
    return null;
  }

  Course? course(String code) {
    for (final entry in courses) {
      if (entry.code.toUpperCase() == code.toUpperCase()) return entry;
    }
    return null;
  }

  String teacherName(String id) => teacher(id)?.name ?? id;
  String roomCode(String id) => room(id)?.code ?? id;
  String courseTitle(String code) => course(code)?.title ?? 'Unknown course';

  List<Room> get activeRooms => rooms.where((room) => room.isActive).toList();

  // -- filtering ----------------------------------------------------------

  void setRole(Role value) {
    role = value;
    notifyListeners();
  }

  void setSection(String value) {
    section = value;
    notifyListeners();
  }

  void setTeacher(String value) {
    teacherId = value;
    notifyListeners();
  }

  void setDay(String value) {
    selectedDay = value;
    notifyListeners();
  }

  List<Session> get visibleSessions {
    final filtered = sessions.where((session) {
      return switch (role) {
        Role.student => session.section == section,
        Role.teacher => session.teacherId == teacherId,
        Role.coordinator || Role.admin => true,
      };
    }).toList()
      ..sort((a, b) => minutesOf(a.startTime).compareTo(minutesOf(b.startTime)));
    return filtered;
  }

  List<Session> sessionsOn(String day) =>
      visibleSessions.where((session) => session.day == day).toList();

  List<ClassTest> get visibleTests {
    final filtered = tests.where((test) {
      return switch (role) {
        Role.student => test.section == section,
        Role.teacher => test.teacherId == teacherId,
        Role.coordinator || Role.admin => true,
      };
    }).toList()
      ..sort((a, b) {
        final byDate = a.date.compareTo(b.date);
        return byDate != 0 ? byDate : minutesOf(a.startTime).compareTo(minutesOf(b.startTime));
      });
    return filtered;
  }

  // -- scheduling ---------------------------------------------------------

  Future<String?> addSession({
    required String courseCode,
    required String assignedTeacher,
    required String roomId,
    required String day,
    required int slot,
    required String sectionCode,
  }) async {
    final (start, end) = timeSlots[slot];
    final targetRoom = room(roomId);
    if (course(courseCode) == null) return 'Pick a course.';
    if (teacher(assignedTeacher) == null) return 'Pick a teacher.';
    if (targetRoom == null) return 'Pick a room.';
    if (!targetRoom.isActive) return '${targetRoom.code} is under maintenance.';

    for (final existing in sessions) {
      if (existing.day != day) continue;
      if (!overlaps(existing.startTime, existing.endTime, start, end)) continue;
      if (existing.teacherId == assignedTeacher) {
        return 'That teacher already has a class in this slot.';
      }
      if (existing.roomId == roomId) {
        return '${targetRoom.code} is already booked in this slot.';
      }
      if (existing.section == sectionCode) {
        return 'Section $sectionCode already has a class in this slot.';
      }
    }

    await _db.insertSession(Session(
      id: _nextId('S', sessions.map((session) => session.id)),
      courseCode: courseCode,
      teacherId: assignedTeacher,
      roomId: roomId,
      day: day,
      startTime: start,
      endTime: end,
      section: sectionCode,
      semester: defaultSemester,
    ));
    await reload();
    return null;
  }

  Future<void> deleteSession(String id) async {
    await _db.deleteSession(id);
    await reload();
  }

  Future<String?> addTest({
    required String courseCode,
    required String assignedTeacher,
    required String roomId,
    required String sectionCode,
    required String type,
    required String date,
    required String start,
    required String end,
    String notes = '',
  }) async {
    final parsed = DateTime.tryParse(date);
    if (parsed == null) return 'Pick a valid date.';
    if (parsed.weekday == 6) return 'Tests cannot be scheduled on Saturday.';
    if (minutesOf(end) <= minutesOf(start)) return 'The end time must be after the start time.';
    if (course(courseCode) == null) return 'Pick a course.';
    if (teacher(assignedTeacher) == null) return 'Pick an invigilator.';
    final targetRoom = room(roomId);
    if (targetRoom == null) return 'Pick a room.';
    if (!targetRoom.isActive) return '${targetRoom.code} is under maintenance.';

    for (final existing in tests) {
      if (existing.date != date) continue;
      if (!overlaps(existing.startTime, existing.endTime, start, end)) continue;
      if (existing.teacherId == assignedTeacher) {
        return 'That teacher is already invigilating at this time.';
      }
      if (existing.roomId == roomId) {
        return '${targetRoom.code} is already used at this time.';
      }
      if (existing.section == sectionCode) {
        return 'Section $sectionCode already has a test at this time.';
      }
    }

    await _db.insertTest(ClassTest(
      id: _nextId('CT', tests.map((test) => test.id)),
      courseCode: courseCode,
      teacherId: assignedTeacher,
      roomId: roomId,
      date: date,
      startTime: start,
      endTime: end,
      type: type,
      section: sectionCode,
      semester: defaultSemester,
      notes: notes.trim(),
    ));
    await reload();
    return null;
  }

  Future<void> deleteTest(String id) async {
    await _db.deleteTest(id);
    await reload();
  }

  // -- directory ----------------------------------------------------------

  Future<String?> addTeacher({
    required String name,
    required String designation,
    required String email,
    required String phone,
  }) async {
    final cleanName = name.trim();
    if (cleanName.isEmpty) return 'Enter the teacher name.';
    if (teachers.any((entry) => entry.name.toLowerCase() == cleanName.toLowerCase())) {
      return 'A teacher with that name already exists.';
    }
    if (!email.contains('@') || email.startsWith('@') || email.endsWith('@')) {
      return 'Enter a valid email address.';
    }
    await _db.insertTeacher(Teacher(
      id: _nextId('T', teachers.map((teacher) => teacher.id)),
      name: cleanName,
      designation: designation,
      email: email.trim(),
      phone: phone.trim(),
    ));
    await reload();
    return null;
  }

  Future<String?> deleteTeacher(String id) async {
    final classes = sessions.where((session) => session.teacherId == id).length;
    final exams = tests.where((test) => test.teacherId == id).length;
    if (classes + exams > 0) {
      return 'Still assigned to $classes class${classes == 1 ? '' : 'es'} and '
          '$exams test${exams == 1 ? '' : 's'}. Reassign them first.';
    }
    await _db.deleteTeacher(id);
    if (teacherId == id) teacherId = null;
    await reload();
    return null;
  }

  Future<String?> addRoom({
    required String code,
    required String type,
    required int capacity,
    required String building,
    required String floor,
    required String status,
  }) async {
    final cleanCode = code.trim();
    if (cleanCode.isEmpty) return 'Enter the room code.';
    if (rooms.any((entry) => entry.code.toLowerCase() == cleanCode.toLowerCase())) {
      return 'That room already exists.';
    }
    if (capacity <= 0) return 'Capacity must be greater than zero.';
    await _db.insertRoom(Room(
      id: _nextId('R', rooms.map((room) => room.id)),
      code: cleanCode,
      type: type,
      capacity: capacity,
      building: building.trim(),
      floor: floor.trim(),
      status: status,
    ));
    await reload();
    return null;
  }

  Future<String?> deleteRoom(String id) async {
    final classes = sessions.where((session) => session.roomId == id).length;
    final exams = tests.where((test) => test.roomId == id).length;
    if (classes + exams > 0) {
      return 'Still booked for $classes class${classes == 1 ? '' : 'es'} and '
          '$exams test${exams == 1 ? '' : 's'}. Move them first.';
    }
    await _db.deleteRoom(id);
    await reload();
    return null;
  }

  Future<String?> addCourse({
    required String code,
    required String title,
    required double credit,
  }) async {
    final cleanCode = code.trim().toUpperCase();
    if (cleanCode.isEmpty) return 'Enter the course code.';
    if (title.trim().isEmpty) return 'Enter the course title.';
    if (courses.any((entry) => entry.code.toUpperCase() == cleanCode)) {
      return 'That course already exists.';
    }
    if (credit <= 0 || credit > 6) return 'Credit must be between 0 and 6.';
    await _db.insertCourse(Course(
      code: cleanCode,
      title: title.trim(),
      credit: credit,
      semester: defaultSemester,
    ));
    await reload();
    return null;
  }

  Future<String?> deleteCourse(String code) async {
    final classes = sessions.where((session) => session.courseCode == code).length;
    final exams = tests.where((test) => test.courseCode == code).length;
    if (classes + exams > 0) {
      return 'Still used by $classes class${classes == 1 ? '' : 'es'} and '
          '$exams test${exams == 1 ? '' : 's'}. Remove them first.';
    }
    await _db.deleteCourse(code);
    await reload();
    return null;
  }

  Future<void> resetDemoData() async {
    await _db.reset();
    await reload();
  }

  String _nextId(String prefix, Iterable<String> ids) {
    var highest = 0;
    for (final id in ids) {
      final value = int.tryParse(id.split('-').last);
      if (value != null && value > highest) highest = value;
    }
    return '$prefix-${(highest + 1).toString().padLeft(3, '0')}';
  }
}
