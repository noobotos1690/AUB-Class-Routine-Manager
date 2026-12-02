// Builds demo/AUB_Routine_Demo.aubdb, an encrypted data file that exercises every feature:
// five departments, faculty in each, shared rooms (one under maintenance), sections A and B,
// Friday classes, all test types, and accounts for every role (one disabled, one that must
// change its password). Run from routine_app/:  dart run tool/make_demo_db.dart
//
// Every demo account's password is its role followed by 123 (admin123, coordinator123,
// teacher123, student123). These are demo credentials, not secrets: import the file, sign in,
// and erase or replace it before real use. They are shorter than the app's own password rule,
// which only applies to passwords set inside the app.
import 'dart:io';

import 'package:aub_routine/data/auth.dart';
import 'package:aub_routine/data/models.dart';
import 'package:aub_routine/data/vault.dart';

String demoPassword(String role) => '${role}123';

String id(String prefix, int index) => '$prefix-${(index + 1).toString().padLeft(3, '0')}';

void main() {
  final departments = <(String, String)>[
    ('CSE', 'Department of Computer Science & Engineering'),
    ('EEE', 'Department of Electrical & Electronic Engineering'),
    ('BBA', 'Department of Business Administration'),
    ('ENG', 'Department of English'),
    ('LAW', 'Department of Law'),
  ];
  String dept(String code) => id('D', departments.indexWhere((d) => d.$1 == code));

  // name, designation, department code
  final faculty = <(String, String, String)>[
    ('Dr. Md. Rafiqul Islam', 'Professor', 'CSE'),
    ('Dr. Shahida Akter', 'Associate Professor', 'CSE'),
    ('Md. Tanvir Hasan', 'Assistant Professor', 'CSE'),
    ('Farhana Yasmin', 'Senior Lecturer', 'CSE'),
    ('Dr. Kamrul Hasan', 'Professor', 'EEE'),
    ('Sabrina Chowdhury', 'Lecturer', 'EEE'),
    ('Dr. Mahbub Alam', 'Associate Professor', 'BBA'),
    ('Nusrat Jahan', 'Lecturer', 'BBA'),
    ('Dr. Selina Parvin', 'Professor', 'ENG'),
    ('Arif Hossain', 'Lecturer', 'ENG'),
    ('Barrister Imran Kabir', 'Assistant Professor', 'LAW'),
    ('Tahmina Sultana', 'Lecturer', 'LAW'),
  ];
  String teacherOf(String name) => id('T', faculty.indexWhere((f) => f.$1 == name));

  // code, type, capacity, building, floor, status
  final rooms = <(String, String, int, String, String, String)>[
    ('C-201', 'Classroom', 45, 'Main Building', '2nd Floor', 'Active'),
    ('C-202', 'Classroom', 45, 'Main Building', '2nd Floor', 'Active'),
    ('C-203', 'Classroom', 40, 'Main Building', '2nd Floor', 'Active'),
    ('C-301', 'Classroom', 60, 'Main Building', '3rd Floor', 'Active'),
    ('C-302', 'Classroom', 60, 'Main Building', '3rd Floor', 'Active'),
    ('LAB-1', 'Lab', 30, 'IT Building', '1st Floor', 'Active'),
    ('LAB-2', 'Lab', 30, 'IT Building', '1st Floor', 'Active'),
    ('LAB-3', 'Lab', 25, 'IT Building', '2nd Floor', 'Maintenance'),
  ];
  String roomOf(String code) => id('R', rooms.indexWhere((r) => r.$1 == code));

  // code, title, credit, department code, faculty, room, sections, classes per week
  final courses = <(String, String, double, String, String, String, List<String>, int)>[
    ('CSE 101', 'Introduction to Computer Science', 3, 'CSE', 'Farhana Yasmin', 'C-201', ['A', 'B'], 2),
    ('CSE 201', 'Data Structures', 3, 'CSE', 'Md. Tanvir Hasan', 'C-202', ['A', 'B'], 2),
    ('CSE 202', 'Data Structures Lab', 1.5, 'CSE', 'Md. Tanvir Hasan', 'LAB-1', ['A', 'B'], 1),
    ('CSE 301', 'Database Management Systems', 3, 'CSE', 'Dr. Md. Rafiqul Islam', 'C-203', ['A'], 2),
    ('CSE 303', 'Operating Systems', 3, 'CSE', 'Dr. Shahida Akter', 'C-203', ['B'], 2),
    ('EEE 101', 'Circuit Theory', 3, 'EEE', 'Dr. Kamrul Hasan', 'C-301', ['A', 'B'], 2),
    ('EEE 102', 'Circuit Theory Lab', 1.5, 'EEE', 'Sabrina Chowdhury', 'LAB-2', ['A'], 1),
    ('BBA 101', 'Principles of Management', 3, 'BBA', 'Dr. Mahbub Alam', 'C-302', ['A', 'B'], 2),
    ('BBA 201', 'Financial Accounting', 3, 'BBA', 'Nusrat Jahan', 'C-302', ['A'], 2),
    ('ENG 101', 'English Composition', 3, 'ENG', 'Dr. Selina Parvin', 'C-201', ['A'], 2),
    ('ENG 205', 'Modern English Poetry', 3, 'ENG', 'Arif Hossain', 'C-202', ['A'], 1),
    ('LAW 101', 'Legal System of Bangladesh', 3, 'LAW', 'Barrister Imran Kabir', 'C-301', ['A'], 2),
    ('LAW 203', 'Law of Contract', 3, 'LAW', 'Tahmina Sultana', 'C-203', ['A'], 1),
  ];

  // Greedy placement: each class takes the first free (day, slot) in its room, starting on a
  // different day per course so the week (including Friday) fills evenly.
  const dayOrder = <int>[0, 2, 4, 1, 3, 5]; // Sun, Tue, Thu, Mon, Wed, Fri
  final sessions = <Map<String, Object?>>[];
  var start = 0;
  for (final (code, _, _, deptCode, teacher, room, sections, perWeek) in courses) {
    for (final section in sections) {
      var placed = 0;
      for (var step = 0; step < days.length * timeSlots.length && placed < perWeek; step++) {
        final day = days[dayOrder[(start + step ~/ timeSlots.length) % days.length]];
        final slot = (start + step) % timeSlots.length;
        final clash = sessions.any((s) =>
            s['day'] == day &&
            s['start_time'] == timeSlots[slot].$1 &&
            (s['teacher_id'] == teacherOf(teacher) ||
                s['room_id'] == roomOf(room) ||
                (s['section'] == section && (s['course_code'] as String).startsWith(deptCode))));
        if (clash) continue;
        sessions.add({
          'session_id': id('S', sessions.length),
          'course_code': code,
          'teacher_id': teacherOf(teacher),
          'room_id': roomOf(room),
          'day': day,
          'start_time': timeSlots[slot].$1,
          'end_time': timeSlots[slot].$2,
          'section': section,
          'semester': defaultSemester,
        });
        placed++;
        step += timeSlots.length; // next class of this course on another day
      }
      if (placed < perWeek) throw StateError('Could not place $code $section');
      start++;
    }
  }

  // course, faculty (invigilator), room, date, start, end, type, section, notes
  final tests = <(String, String, String, String, String, String, String, String, String)>[
    ('CSE 201', 'Md. Tanvir Hasan', 'C-202', '2026-12-06', '10:00', '11:00', 'Class Test', 'A', 'Arrays, linked lists and stacks'),
    ('CSE 201', 'Farhana Yasmin', 'C-201', '2026-12-06', '10:00', '11:00', 'Class Test', 'B', 'Same paper, parallel section'),
    ('CSE 301', 'Dr. Md. Rafiqul Islam', 'C-203', '2026-12-07', '14:00', '14:45', 'Quiz', 'A', 'SQL joins and normalisation'),
    ('EEE 101', 'Dr. Kamrul Hasan', 'C-301', '2026-12-08', '09:00', '10:00', 'Class Test', 'B', "Kirchhoff's laws"),
    ('BBA 101', 'Nusrat Jahan', 'C-302', '2026-12-09', '11:30', '13:00', 'Midterm', 'A', 'Chapters 1 to 6'),
    ('ENG 101', 'Dr. Selina Parvin', 'C-201', '2026-12-10', '15:00', '16:00', 'Quiz', 'A', 'Essay structure'),
    ('LAW 101', 'Tahmina Sultana', 'C-301', '2026-12-11', '10:00', '11:30', 'Midterm', 'A', 'Friday test: constitution and courts'),
    ('CSE 303', 'Dr. Shahida Akter', 'C-203', '2027-01-10', '09:00', '10:30', 'Midterm', 'B', 'Processes, threads and scheduling'),
  ];

  // username, role, department code, linked faculty, active, must change password
  final accounts = <(String, String, String, String?, bool, bool)>[
    ('admin', 'admin', '', null, true, false),
    ('cse.coord', 'coordinator', 'CSE', null, true, false),
    ('bba.coord', 'coordinator', 'BBA', null, true, false),
    ('t.tanvir', 'teacher', 'CSE', 'Md. Tanvir Hasan', true, false),
    ('t.kamrul', 'teacher', 'EEE', 'Dr. Kamrul Hasan', true, false),
    ('s.cse', 'student', 'CSE', null, true, false),
    ('s.eee', 'student', 'EEE', null, true, true),
    ('s.former', 'student', 'LAW', null, false, false),
  ];

  final hashes = <String, String>{
    for (final role in accounts.map((a) => a.$2).toSet()) role: hashPassword(demoPassword(role)),
  };
  final tables = <String, List<Map<String, Object?>>>{
    'departments': [
      for (var i = 0; i < departments.length; i++)
        {'department_id': id('D', i), 'code': departments[i].$1, 'name': departments[i].$2, 'active': 1},
    ],
    'teachers': [
      for (var i = 0; i < faculty.length; i++)
        {
          'teacher_id': id('T', i),
          'name': faculty[i].$1,
          'designation': faculty[i].$2,
          'email': '${faculty[i].$1.toLowerCase().replaceAll(RegExp(r'^(dr|barrister|md)\. |\.'), '').replaceAll(RegExp(r'[^a-z]+'), '.')}@aub.edu.bd',
          'phone': '01711-${(200000 + i * 7919).toString().substring(0, 3)} ${(100 + i * 37).toString()}',
          'department_id': dept(faculty[i].$3),
        },
    ],
    'rooms': [
      for (var i = 0; i < rooms.length; i++)
        {
          'room_id': id('R', i),
          'room_code': rooms[i].$1,
          'room_type': rooms[i].$2,
          'capacity': rooms[i].$3,
          'building': rooms[i].$4,
          'floor': rooms[i].$5,
          'status': rooms[i].$6,
        },
    ],
    'courses': [
      for (final course in courses)
        {
          'course_code': course.$1,
          'title': course.$2,
          'credit': course.$3,
          'semester': defaultSemester,
          'department_id': dept(course.$4),
        },
    ],
    'sessions': sessions,
    'tests': [
      for (var i = 0; i < tests.length; i++)
        {
          'test_id': id('CT', i),
          'course_code': tests[i].$1,
          'teacher_id': teacherOf(tests[i].$2),
          'room_id': roomOf(tests[i].$3),
          'date': tests[i].$4,
          'start_time': tests[i].$5,
          'end_time': tests[i].$6,
          'test_type': tests[i].$7,
          'section': tests[i].$8,
          'semester': defaultSemester,
          'notes': tests[i].$9,
        },
    ],
    'users': [
      for (var i = 0; i < accounts.length; i++)
        {
          'user_id': id('U', i),
          'username': accounts[i].$1,
          'password_hash': hashes[accounts[i].$2],
          'role': accounts[i].$2,
          'department_id': accounts[i].$3.isEmpty ? '' : dept(accounts[i].$3),
          'teacher_id': accounts[i].$4 == null ? null : teacherOf(accounts[i].$4!),
          'active': accounts[i].$5 ? 1 : 0,
          'must_change_password': accounts[i].$6 ? 1 : 0,
          'last_login_at': null,
        },
    ],
  };

  _check(tables);
  final out = File('../demo/AUB_Routine_Demo.aubdb')..createSync(recursive: true);
  out.writeAsStringSync(sealVault(tables, '2026-12-02T00:00:00.000Z', newDataKey()));
  final opened = unlockVault(out.readAsStringSync(), 'admin', demoPassword('admin'))!;
  if (opened.tables['sessions']!.length != sessions.length) throw StateError('Round trip failed');
  if (unlockVault(out.readAsStringSync(), 's.cse', demoPassword('student')) == null ||
      unlockVault(out.readAsStringSync(), 's.cse', demoPassword('admin')) != null) {
    throw StateError('Per-role passwords do not unlock as expected');
  }
  stdout.writeln('Wrote ${out.path}: ${sessions.length} classes, ${tests.length} tests, '
      '${accounts.length} accounts. Friday classes: '
      '${sessions.where((s) => s['day'] == 'Friday').length}.');
}

/// The app's scheduling rules, so the demo can never contain a clash the app would refuse.
void _check(Map<String, List<Map<String, Object?>>> tables) {
  final deptOf = {for (final c in tables['courses']!) c['course_code']: c['department_id']};
  final active = {
    for (final r in tables['rooms']!)
      if (r['status'] == 'Active') r['room_id'],
  };
  void rules(List<Map<String, Object?>> rows, String dateKey) {
    for (final a in rows) {
      if (!active.contains(a['room_id'])) throw StateError('$a uses an inactive room');
      if (dateKey == 'date' && DateTime.parse(a['date'] as String).weekday == DateTime.saturday) {
        throw StateError('$a is on Saturday');
      }
      for (final b in rows) {
        if (identical(a, b) || a[dateKey] != b[dateKey]) continue;
        if (!overlaps(a['start_time'] as String, a['end_time'] as String,
            b['start_time'] as String, b['end_time'] as String)) {
          continue;
        }
        final sameSection =
            a['section'] == b['section'] && deptOf[a['course_code']] == deptOf[b['course_code']];
        if (a['teacher_id'] == b['teacher_id'] || a['room_id'] == b['room_id'] || sameSection) {
          throw StateError('Clash: $a and $b');
        }
      }
    }
  }

  rules(tables['sessions']!, 'day');
  rules(tables['tests']!, 'date');
  final days = tables['sessions']!.map((s) => s['day']).toSet();
  if (!days.contains('Friday') || days.contains('Saturday')) throw StateError('Bad week: $days');
}
