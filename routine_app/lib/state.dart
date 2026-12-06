import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart' show ThemeMode;
import 'package:flutter/services.dart';

import 'data/auth.dart';
import 'data/database.dart';
import 'data/models.dart';
import 'data/vault.dart';
import 'report.dart';

enum Role { student, teacher, coordinator, admin }

extension RoleLabel on Role {
  String get label => switch (this) {
        Role.student => 'Student',
        Role.teacher => 'Teacher',
        Role.coordinator => 'Coordinator',
        Role.admin => 'Admin',
      };

  /// Roles this role may create, and whose accounts it may manage.
  List<Role> get creatable => switch (this) {
        Role.admin => Role.values,
        Role.coordinator => const <Role>[Role.student, Role.teacher],
        _ => const <Role>[],
      };
}

Role roleOf(String id) =>
    Role.values.firstWhere((role) => role.name == id, orElse: () => Role.student);

/// File picker, file I/O, PBKDF2 and the Google Drive backup live in MainActivity.kt.
const MethodChannel _platform = MethodChannel('bd.edu.aub.aub_routine/files');
const MethodChannel _backup = MethodChannel('bd.edu.aub.aub_routine/backup');
const EventChannel _backupProgress = EventChannel('bd.edu.aub.aub_routine/backup_progress');

/// PBKDF2-HMAC-SHA256 on the Android side, off the UI thread. The pure-Dart version
/// takes about 25 seconds for 600k iterations on a Pixel 7.
Future<Uint8List> _derive(String password, List<int> salt, int iterations) async =>
    (await _platform.invokeMethod<Uint8List>('pbkdf2', <String, Object?>{
      'password': utf8.encode(password),
      'salt': Uint8List.fromList(salt),
      'iterations': iterations,
    }))!;

Future<bool> _verify(String password, String hash) async {
  if (password.isEmpty) return false;
  try {
    final (iterations, salt, _) = parseHash(hash);
    return digestMatches(hash, await _derive(password, salt, iterations));
  } catch (_) {
    return false;
  }
}

Future<String> _hash(String password) async {
  final salt = randomBytes(16);
  return formatHash(hashIterations, salt, await _derive(password, salt, hashIterations));
}

Future<VaultContents?> _unlock(String text, String username, String password) async {
  final slot = vaultSlot(text, username);
  if (slot == null || password.isEmpty) return null;
  return unlockVaultWithDigest(text, username, await _derive(password, slot.$2, slot.$1));
}

/// A data file chosen in the Android file picker (Google Drive or local storage).
class PickedFile {
  const PickedFile(this.uri, this.name, this.text);

  final String uri;
  final String name;
  final String text;
}

/// Google Drive backup settings and the outcome of the last run, kept by the native side.
class BackupStatus {
  const BackupStatus({
    this.configured = false,
    this.email,
    this.frequency = 'off',
    this.wifiOnly = true,
    this.lastBackupAt,
    this.lastBackupSize = 0,
    this.lastError,
  });

  factory BackupStatus.fromMap(Map<String, Object?> map) {
    final at = (map['lastBackupAt'] as num?)?.toInt() ?? 0;
    return BackupStatus(
      configured: map['configured'] == true,
      email: map['email'] as String?,
      frequency: map['frequency'] as String? ?? 'off',
      wifiOnly: map['wifiOnly'] as bool? ?? true,
      lastBackupAt: at > 0 ? DateTime.fromMillisecondsSinceEpoch(at) : null,
      lastBackupSize: (map['lastBackupSize'] as num?)?.toInt() ?? 0,
      lastError: map['lastError'] as String?,
    );
  }

  /// False until a Web client ID is in res/values/google_oauth.xml.
  final bool configured;
  final String? email;
  final String frequency; // off | daily | weekly
  final bool wifiOnly;
  final DateTime? lastBackupAt;
  final int lastBackupSize;
  final String? lastError;
}

/// The backup found in the user's Drive appDataFolder.
class RemoteBackup {
  const RemoteBackup(this.modified, this.size);

  final DateTime? modified;
  final int size;
}

/// Owns the in-memory copy of the SQLite data and all business rules.
/// Lists stay small (a university timetable), so a full reload after each write is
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

  /// Department every tab is filtered to; null shows all departments.
  String? deptId;
  String? databasePath;

  BackupStatus backup = const BackupStatus();
  bool backupBusy = false;
  String backupPhase = '';
  double? backupProgress;
  StreamSubscription<Object?>? _progress;

  List<Department> departments = <Department>[];
  List<AppUser> users = <AppUser>[];
  List<Teacher> teachers = <Teacher>[];
  List<Room> rooms = <Room>[];
  List<Course> courses = <Course>[];
  List<Session> sessions = <Session>[];
  List<ClassTest> tests = <ClassTest>[];

  /// No accounts yet: show the first-run setup instead of the login screen.
  bool get needsSetup => users.isEmpty;

  Future<void> init() async {
    final saved = await _db.setting('theme_mode');
    themeMode = switch (saved) {
      'light' => ThemeMode.light,
      'dark' => ThemeMode.dark,
      _ => ThemeMode.system,
    };
    await reload();
    await _dataKey(); // the scheduled backup seals with it, even before any export
    _progress = _backupProgress.receiveBroadcastStream().listen(_onProgress);
    await refreshBackup();
    databasePath = await _db.databasePath();
    notifyListeners();
  }

  // -- auth ---------------------------------------------------------------

  Future<String?> login(String username, String password) async {
    final user = await _db.userByName(username);
    if (user == null || !user.active || !await _verify(password, user.passwordHash)) {
      return 'Invalid username or password.';
    }
    await _db.touchLogin(user.id);
    _signIn(user);
    return null;
  }

  void _signIn(AppUser user) {
    currentUser = user;
    role = roleOf(user.role);
    teacherId = user.teacherId ?? teacherId;
    deptId = user.departmentId.isEmpty ? null : user.departmentId;
    notifyListeners();
  }

  void logout() {
    currentUser = null;
    notifyListeners();
  }

  /// Creates the first admin on an empty device.
  Future<String?> setup(String username, String password, String confirm) async {
    if (!needsSetup) return 'This device is already set up.';
    final name = username.trim();
    final problem = _usernameProblem(name) ?? _passwordProblem(name, password, confirm);
    if (problem != null) return problem;
    await _db.put('users', <String, Object?>{
      'user_id': 'U-001',
      'username': name,
      'password_hash': await _hash(password),
      'role': Role.admin.name,
      'department_id': '',
      'teacher_id': null,
      'active': 1,
      'must_change_password': 0,
    });
    await _changed();
    _signIn(users.first);
    return null;
  }

  Future<String?> changeOwnPassword(String current, String next, String confirm) async {
    final user = currentUser;
    if (user == null) return 'Sign in first.';
    if (!await _verify(current, user.passwordHash)) return 'Current password is incorrect.';
    if (current == next) return 'Choose a password different from the current one.';
    final problem = _passwordProblem(user.username, next, confirm);
    if (problem != null) return problem;
    await _db.updateUser(user.id, <String, Object?>{
      'password_hash': await _hash(next),
      'must_change_password': 0,
    });
    await _changed();
    return null;
  }

  String? _passwordProblem(String username, String next, String confirm) {
    if (next.length < 10 ||
        !RegExp(r'[A-Za-z]').hasMatch(next) ||
        !RegExp(r'\d').hasMatch(next)) {
      return 'Password must be at least 10 characters with a letter and a digit.';
    }
    if (username.isNotEmpty && next.toLowerCase().contains(username.toLowerCase())) {
      return 'Password must not contain the username.';
    }
    if (next != confirm) return 'Passwords do not match.';
    return null;
  }

  String? _usernameProblem(String name) {
    if (!RegExp(r'^[A-Za-z0-9._-]{3,32}$').hasMatch(name)) {
      return 'Username must be 3 to 32 letters, digits, dots, dashes or underscores.';
    }
    if (users.any((user) => user.username.toLowerCase() == name.toLowerCase())) {
      return 'That username is already taken.';
    }
    return null;
  }

  /// Admin and coordinator share the manage dashboards.
  bool get isManager => role == Role.coordinator || role == Role.admin;

  bool get isAdmin => role == Role.admin;

  // -- accounts -------------------------------------------------------------

  /// Another account this user may edit: a role it can create, and for a coordinator
  /// only inside its own department. Nobody manages their own account from this list.
  bool canManage(AppUser user) {
    final me = currentUser;
    if (me == null || user.id == me.id) return false;
    if (!role.creatable.contains(roleOf(user.role))) return false;
    return isAdmin || user.departmentId == me.departmentId;
  }

  List<AppUser> get manageableUsers =>
      users.where((user) => canManage(user) && _inDept(user.departmentId)).toList();

  Future<String?> addUser({
    required String username,
    required Role newRole,
    required String departmentId,
    String? linkedTeacher,
    required String password,
    required String confirm,
  }) async {
    if (!role.creatable.contains(newRole)) return 'You cannot create ${newRole.label} accounts.';
    if (!isAdmin && departmentId != currentUser?.departmentId) {
      return 'You can only add accounts to your own department.';
    }
    if (newRole != Role.admin && department(departmentId) == null) return 'Pick a department.';
    if (newRole == Role.teacher && teacher(linkedTeacher ?? '') == null) {
      return 'Link the account to a faculty member.';
    }
    final name = username.trim();
    final problem = _usernameProblem(name) ?? _passwordProblem(name, password, confirm);
    if (problem != null) return problem;
    await _db.put('users', <String, Object?>{
      'user_id': _nextId('U', users.map((user) => user.id)),
      'username': name,
      'password_hash': await _hash(password),
      'role': newRole.name,
      'department_id': departmentId,
      'teacher_id': newRole == Role.teacher ? linkedTeacher : null,
      'active': 1,
      'must_change_password': 1,
    });
    await _changed();
    return null;
  }

  /// Sets a new password without ever showing the old one. The user must pick their own
  /// password at the next sign-in, so the person who set it does not keep knowing it.
  Future<String?> setUserPassword(AppUser user, String next, String confirm) async {
    if (!canManage(user)) return 'You cannot change this account.';
    final problem = _passwordProblem(user.username, next, confirm);
    if (problem != null) return problem;
    await _db.updateUser(user.id, <String, Object?>{
      'password_hash': await _hash(next),
      'must_change_password': 1,
    });
    await _changed();
    return null;
  }

  Future<String?> setUserActive(AppUser user, bool active) async {
    if (!canManage(user)) return 'You cannot change this account.';
    await _db.updateUser(user.id, <String, Object?>{'active': active ? 1 : 0});
    await _changed();
    return null;
  }

  Future<String?> deleteUser(AppUser user) async {
    if (!canManage(user)) return 'You cannot delete this account.';
    await _db.remove('users', 'user_id', user.id);
    await _changed();
    return null;
  }

  // -- departments ----------------------------------------------------------

  Department? department(String id) => departments.where((dept) => dept.id == id).firstOrNull;

  String deptCode(String id) => department(id)?.code ?? '';

  String deptOfCourse(String code) => course(code)?.departmentId ?? '';

  /// Departments this user can switch to. Coordinators are locked to their own.
  List<Department> get selectableDepartments => role == Role.coordinator
      ? departments.where((dept) => dept.id == currentUser?.departmentId).toList()
      : departments;

  /// Departments this user may add or change records in.
  List<Department> get editableDepartments =>
      departments.where((dept) => _mayEdit(dept.id)).toList();

  void setDepartment(String? id) {
    deptId = id;
    notifyListeners();
  }

  bool _mayEdit(String departmentId) =>
      isAdmin || (role == Role.coordinator && departmentId == currentUser?.departmentId);

  bool _inDept(String departmentId) => deptId == null || departmentId == deptId;

  Future<String?> addDepartment(String code, String name) async {
    if (!isAdmin) return 'Only an admin can add departments.';
    final cleanCode = code.trim().toUpperCase();
    final cleanName = name.trim();
    if (cleanCode.isEmpty || cleanName.isEmpty) return 'Enter the department code and name.';
    if (departments.any((dept) => dept.code == cleanCode)) return 'That department already exists.';
    await _db.put('departments', <String, Object?>{
      'department_id': _nextId('D', departments.map((dept) => dept.id)),
      'code': cleanCode,
      'name': cleanName,
      'active': 1,
    });
    await _changed();
    return null;
  }

  Future<String?> deleteDepartment(String id) async {
    if (!isAdmin) return 'Only an admin can delete departments.';
    final faculty = teachers.where((entry) => entry.departmentId == id).length;
    final courseCount = courses.where((entry) => entry.departmentId == id).length;
    final accounts = users.where((entry) => entry.departmentId == id).length;
    if (faculty + courseCount + accounts > 0) {
      return 'Still used by $faculty faculty, $courseCount course${courseCount == 1 ? '' : 's'} '
          'and $accounts account${accounts == 1 ? '' : 's'}. Move or delete them first.';
    }
    await _db.remove('departments', 'department_id', id);
    if (deptId == id) deptId = null;
    await _changed();
    return null;
  }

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
    departments = await _db.departments();
    users = await _db.users();
    teachers = await _db.teachers();
    rooms = await _db.rooms();
    courses = await _db.courses();
    sessions = await _db.sessions();
    tests = await _db.tests();
    teacherId ??= teachers.isEmpty ? null : teachers.first.id;
    // An admin may have changed or removed the signed-in account.
    final me = currentUser;
    if (me != null) {
      currentUser = users.where((user) => user.id == me.id && user.active).firstOrNull;
      if (currentUser != null) role = roleOf(currentUser!.role);
    }
    loading = false;
    notifyListeners();
  }

  // -- lookups ------------------------------------------------------------

  Teacher? teacher(String id) => teachers.where((entry) => entry.id == id).firstOrNull;

  Room? room(String id) => rooms.where((entry) => entry.id == id).firstOrNull;

  Course? course(String code) =>
      courses.where((entry) => entry.code.toUpperCase() == code.toUpperCase()).firstOrNull;

  String teacherName(String id) => teacher(id)?.name ?? id;
  String roomCode(String id) => room(id)?.code ?? id;
  String courseTitle(String code) => course(code)?.title ?? 'Unknown course';

  List<Room> get activeRooms => rooms.where((room) => room.isActive).toList();

  List<Teacher> get visibleTeachers =>
      teachers.where((entry) => _inDept(entry.departmentId)).toList();

  List<Course> get visibleCourses =>
      courses.where((entry) => _inDept(entry.departmentId)).toList();

  /// Courses in the current department filter that this user may schedule.
  List<Course> get schedulableCourses =>
      visibleCourses.where((entry) => _mayEdit(entry.departmentId)).toList();

  // -- filtering ----------------------------------------------------------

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

  bool _visible(String teacher, String sectionCode, String courseCode) => switch (role) {
        Role.teacher => teacher == teacherId,
        Role.student => sectionCode == section && _inDept(deptOfCourse(courseCode)),
        Role.coordinator || Role.admin => _inDept(deptOfCourse(courseCode)),
      };

  List<Session> get visibleSessions {
    return sessions
        .where((session) => _visible(session.teacherId, session.section, session.courseCode))
        .toList()
      ..sort((a, b) => minutesOf(a.startTime).compareTo(minutesOf(b.startTime)));
  }

  List<Session> sessionsOn(String day) =>
      visibleSessions.where((session) => session.day == day).toList();

  List<ClassTest> get visibleTests {
    return tests.where((test) => _visible(test.teacherId, test.section, test.courseCode)).toList()
      ..sort((a, b) {
        final byDate = a.date.compareTo(b.date);
        return byDate != 0 ? byDate : minutesOf(a.startTime).compareTo(minutesOf(b.startTime));
      });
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
    final targetCourse = course(courseCode);
    if (targetCourse == null) return 'Pick a course.';
    if (!_mayEdit(targetCourse.departmentId)) {
      return 'You can only schedule classes for your own department.';
    }
    if (teacher(assignedTeacher) == null) return 'Pick a faculty member.';
    if (targetRoom == null) return 'Pick a room.';
    if (!targetRoom.isActive) return '${targetRoom.code} is under maintenance.';

    for (final existing in sessions) {
      if (existing.day != day) continue;
      if (!overlaps(existing.startTime, existing.endTime, start, end)) continue;
      if (existing.teacherId == assignedTeacher) {
        return 'That faculty member already has a class in this slot.';
      }
      if (existing.roomId == roomId) {
        return '${targetRoom.code} is already booked in this slot.';
      }
      if (existing.section == sectionCode &&
          deptOfCourse(existing.courseCode) == targetCourse.departmentId) {
        return 'Section $sectionCode of ${deptCode(targetCourse.departmentId)} already has a '
            'class in this slot.';
      }
    }

    await _db.insertSession(Session(
      id: _nextId('S', sessions.map((session) => session.id)),
      courseCode: targetCourse.code,
      teacherId: assignedTeacher,
      roomId: roomId,
      day: day,
      startTime: start,
      endTime: end,
      section: sectionCode,
      semester: defaultSemester,
    ));
    await _changed();
    return null;
  }

  Future<void> deleteSession(String id) async {
    await _db.deleteSession(id);
    await _changed();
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
    if (parsed.weekday == DateTime.saturday) return 'Tests cannot be scheduled on Saturday.';
    if (minutesOf(end) <= minutesOf(start)) return 'The end time must be after the start time.';
    final targetCourse = course(courseCode);
    if (targetCourse == null) return 'Pick a course.';
    if (!_mayEdit(targetCourse.departmentId)) {
      return 'You can only schedule tests for your own department.';
    }
    if (teacher(assignedTeacher) == null) return 'Pick an invigilator.';
    final targetRoom = room(roomId);
    if (targetRoom == null) return 'Pick a room.';
    if (!targetRoom.isActive) return '${targetRoom.code} is under maintenance.';

    for (final existing in tests) {
      if (existing.date != date) continue;
      if (!overlaps(existing.startTime, existing.endTime, start, end)) continue;
      if (existing.teacherId == assignedTeacher) {
        return 'That faculty member is already invigilating at this time.';
      }
      if (existing.roomId == roomId) {
        return '${targetRoom.code} is already used at this time.';
      }
      if (existing.section == sectionCode &&
          deptOfCourse(existing.courseCode) == targetCourse.departmentId) {
        return 'Section $sectionCode of ${deptCode(targetCourse.departmentId)} already has a '
            'test at this time.';
      }
    }

    await _db.insertTest(ClassTest(
      id: _nextId('CT', tests.map((test) => test.id)),
      courseCode: targetCourse.code,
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
    await _changed();
    return null;
  }

  Future<void> deleteTest(String id) async {
    await _db.deleteTest(id);
    await _changed();
  }

  // -- directory ----------------------------------------------------------

  Future<String?> addTeacher({
    required String name,
    required String designation,
    required String email,
    required String phone,
    required String departmentId,
  }) async {
    final cleanName = name.trim();
    if (cleanName.isEmpty) return 'Enter the faculty member\'s name.';
    if (department(departmentId) == null) return 'Pick a department.';
    if (!_mayEdit(departmentId)) return 'You can only add faculty to your own department.';
    if (teachers.any((entry) => entry.name.toLowerCase() == cleanName.toLowerCase())) {
      return 'A faculty member with that name already exists.';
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
      departmentId: departmentId,
    ));
    await _changed();
    return null;
  }

  Future<String?> deleteTeacher(String id) async {
    final entry = teacher(id);
    if (entry != null && !_mayEdit(entry.departmentId)) {
      return 'You can only remove faculty from your own department.';
    }
    final classes = sessions.where((session) => session.teacherId == id).length;
    final exams = tests.where((test) => test.teacherId == id).length;
    if (classes + exams > 0) {
      return 'Still assigned to $classes class${classes == 1 ? '' : 'es'} and '
          '$exams test${exams == 1 ? '' : 's'}. Reassign them first.';
    }
    final account = users.where((user) => user.teacherId == id).firstOrNull;
    if (account != null) return 'Linked to the account ${account.username}. Delete it first.';
    await _db.deleteTeacher(id);
    if (teacherId == id) teacherId = null;
    await _changed();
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
    await _changed();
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
    await _changed();
    return null;
  }

  Future<String?> addCourse({
    required String code,
    required String title,
    required double credit,
    required String departmentId,
  }) async {
    final cleanCode = code.trim().toUpperCase();
    if (cleanCode.isEmpty) return 'Enter the course code.';
    if (title.trim().isEmpty) return 'Enter the course title.';
    if (department(departmentId) == null) return 'Pick a department.';
    if (!_mayEdit(departmentId)) return 'You can only add courses to your own department.';
    if (courses.any((entry) => entry.code.toUpperCase() == cleanCode)) {
      return 'That course already exists.';
    }
    if (credit <= 0 || credit > 6) return 'Credit must be between 0 and 6.';
    await _db.insertCourse(Course(
      code: cleanCode,
      title: title.trim(),
      credit: credit,
      semester: defaultSemester,
      departmentId: departmentId,
    ));
    await _changed();
    return null;
  }

  Future<String?> deleteCourse(String code) async {
    final entry = course(code);
    if (entry != null && !_mayEdit(entry.departmentId)) {
      return 'You can only remove courses from your own department.';
    }
    final classes = sessions.where((session) => session.courseCode == code).length;
    final exams = tests.where((test) => test.courseCode == code).length;
    if (classes + exams > 0) {
      return 'Still used by $classes class${classes == 1 ? '' : 'es'} and '
          '$exams test${exams == 1 ? '' : 's'}. Remove them first.';
    }
    await _db.deleteCourse(code);
    await _changed();
    return null;
  }

  /// Deletes every department, faculty member, room, course, class, test and account
  /// except the signed-in admin. Automatic backups are turned off first, so a scheduled run
  /// cannot replace the backup in Google Drive with the empty database.
  Future<String?> eraseAll() async {
    final me = currentUser;
    if (!isAdmin || me == null) return 'Only an admin can erase all data.';
    await _pauseAutoBackup();
    await _db.wipe(me.id);
    deptId = null;
    teacherId = null;
    await _changed();
    return null;
  }

  String _nextId(String prefix, Iterable<String> ids) {
    var highest = 0;
    for (final id in ids) {
      final value = int.tryParse(id.split('-').last);
      if (value != null && value > highest) highest = value;
    }
    return '$prefix-${(highest + 1).toString().padLeft(3, '0')}';
  }

  // -- printing -----------------------------------------------------------------

  /// Opens Android's print dialog (a printer or "Save as PDF") with an A4 report of what
  /// this user currently sees. Returns an error message, or null.
  Future<String?> printReport(ReportKind kind) async {
    try {
      final logo = await rootBundle.load('assets/aub_logo.png');
      final html = buildReportHtml(
          this, kind, base64Encode(logo.buffer.asUint8List()), DateTime.now());
      await _platform.invokeMethod<void>(
          'printHtml', <String, Object?>{'html': html, 'name': 'AUB ${kind.label}'});
      return null;
    } on PlatformException catch (error) {
      return error.message ?? 'Printing is not available on this phone.';
    }
  }

  // -- data files (export / import) ------------------------------------------

  /// Every local write lands here: stamp the change and refresh.
  Future<void> _changed() async {
    await _db.setSetting('updated_at', DateTime.now().toUtc().toIso8601String());
    await reload();
  }

  /// The key that seals data files and Drive backups. Created once, kept in the database.
  Future<Uint8List> _dataKey() async {
    final saved = await _db.setting('data_key');
    if (saved != null && saved.isNotEmpty) return base64Decode(saved);
    final key = newDataKey();
    await _db.setSetting('data_key', base64Encode(key));
    return key;
  }

  Future<String> _sealed() async =>
      sealVault(await _db.snapshot(), await _db.setting('updated_at') ?? '', await _dataKey());

  Future<String> _read(String uri) async {
    final bytes = await _platform.invokeMethod<Uint8List>('read', <String, Object?>{'uri': uri});
    return utf8.decode(bytes ?? Uint8List(0));
  }

  Future<void> _write(String uri, String text) => _platform
      .invokeMethod<void>('write', <String, Object?>{'uri': uri, 'bytes': utf8.encode(text)});

  Future<String> _name(String uri) async =>
      await _platform.invokeMethod<String>('name', <String, Object?>{'uri': uri}) ?? 'data file';

  Future<void> _apply(VaultContents contents) async {
    await _db.restore(contents.tables);
    await _db.setSetting('updated_at', contents.updatedAt);
    await _db.setSetting('data_key', base64Encode(contents.dataKey));
    await reload();
  }

  /// Saves a one-off encrypted copy anywhere the file picker offers.
  Future<String?> exportData() async {
    if (!isAdmin) return 'Only an admin can export data.';
    try {
      final now = DateTime.now();
      final stamp = '${now.year}-${now.month.toString().padLeft(2, '0')}-'
          '${now.day.toString().padLeft(2, '0')}';
      final uri = await _platform
          .invokeMethod<String>('create', <String, Object?>{'name': 'AUB Routine $stamp.aubdb'});
      if (uri == null) return null;
      await _write(uri, await _sealed());
      await _platform.invokeMethod<void>('release', <String, Object?>{'uri': uri});
      return 'Encrypted data file saved.';
    } on PlatformException catch (error) {
      return 'Could not save the file: ${error.message ?? error.code}';
    }
  }

  Future<PickedFile?> pickDataFile() async {
    final uri = await _platform.invokeMethod<String>('open');
    if (uri == null) return null;
    return PickedFile(uri, await _name(uri), await _read(uri));
  }

  /// Unlocks [file] with an account stored inside it, replaces all local data with the
  /// file's contents and signs that account in. Automatic backups are turned off so the
  /// imported data never overwrites the backup in Google Drive by accident.
  Future<String?> importData(PickedFile file, String username, String password) async {
    if (!needsSetup && !isAdmin) return 'Only an admin can replace the data on this phone.';
    final VaultContents? contents;
    try {
      contents = await _unlock(file.text, username.trim(), password);
    } on FormatException catch (error) {
      return error.message;
    } catch (error) {
      return 'Could not read the file: $error';
    }
    if (contents == null) return 'Invalid username or password for this file.';
    try {
      await _platform.invokeMethod<void>('release', <String, Object?>{'uri': file.uri});
    } on PlatformException {
      // Not every provider grants a persistable permission; nothing to release then.
    }
    await _pauseAutoBackup();
    await _apply(contents);
    final user = await _db.userByName(username);
    if (user == null) return 'That account is not in the file.';
    _signIn(user);
    return null;
  }

  // -- Google Drive backup ----------------------------------------------------

  Future<void> refreshBackup() async {
    try {
      backup = BackupStatus.fromMap(
          await _backup.invokeMapMethod<String, Object?>('status') ?? const <String, Object?>{});
    } on PlatformException {
      // Keep the last known status.
    }
    notifyListeners();
  }

  /// Credential Manager sign-in plus Drive consent. Returns an error message, or null.
  Future<String?> googleSignIn() async {
    try {
      await _backup.invokeMethod<String>('signIn');
      return null;
    } on PlatformException catch (error) {
      return error.message ?? error.code;
    } finally {
      await refreshBackup();
    }
  }

  Future<void> googleSignOut() async {
    await _backup.invokeMethod<void>('signOut');
    await refreshBackup();
  }

  /// The backup stored for the signed-in Google account: (backup or null, error or null).
  Future<(RemoteBackup?, String?)> findBackup() async {
    try {
      final found = await _backup.invokeMapMethod<String, Object?>('find');
      if (found == null) return (null, null);
      return (
        RemoteBackup(
          DateTime.tryParse(found['modifiedTime'] as String? ?? '')?.toLocal(),
          (found['size'] as num?)?.toInt() ?? 0,
        ),
        null,
      );
    } on PlatformException catch (error) {
      return (null, error.message ?? error.code);
    } finally {
      await refreshBackup();
    }
  }

  /// Closes the database so the native side can checkpoint the WAL and copy a clean file,
  /// then uploads it. The connection reopens on the next read.
  Future<String?> backupNow() async {
    if (!isAdmin) return 'Only an admin can back up.';
    return _busy(() async {
      await _db.close();
      return _backup.invokeMethod<Object?>('backupNow');
    });
  }

  Future<String?> downloadBackup() => _busy(() => _backup.invokeMethod<Object?>('download'));

  /// Replaces the database with the downloaded backup; on success the app restarts and this
  /// never returns. Returns an error message otherwise.
  Future<String?> restoreBackup(String username, String password) async {
    if (!needsSetup && !isAdmin) return 'Only an admin can restore a backup.';
    await _db.close();
    try {
      final ok = await _backup.invokeMethod<bool>(
          'restore', <String, Object?>{'username': username.trim(), 'password': password});
      return ok == false ? 'Invalid username or password for this backup.' : null;
    } on PlatformException catch (error) {
      return error.message ?? error.code;
    }
  }

  Future<void> setBackupSchedule(String frequency, bool wifiOnly) async {
    await _backup.invokeMethod<void>(
        'schedule', <String, Object?>{'frequency': frequency, 'wifiOnly': wifiOnly});
    await refreshBackup();
  }

  Future<void> _pauseAutoBackup() async {
    if (backup.frequency != 'off') await setBackupSchedule('off', backup.wifiOnly);
  }

  Future<String?> _busy(Future<Object?> Function() work) async {
    backupBusy = true;
    backupPhase = 'preparing';
    backupProgress = null;
    notifyListeners();
    try {
      await work();
      return null;
    } on PlatformException catch (error) {
      return error.message ?? error.code;
    } finally {
      backupBusy = false;
      backupProgress = null;
      await refreshBackup();
    }
  }

  void _onProgress(Object? event) {
    final map = event as Map;
    backupPhase = map['phase'] as String? ?? '';
    final total = (map['total'] as num?)?.toInt() ?? 0;
    final done = (map['done'] as num?)?.toInt() ?? 0;
    backupProgress = total > 0 ? (done / total).clamp(0.0, 1.0) : null;
    notifyListeners();
  }

  @override
  void dispose() {
    _progress?.cancel();
    super.dispose();
  }
}
