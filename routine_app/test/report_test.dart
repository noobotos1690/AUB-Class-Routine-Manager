import 'package:aub_routine/data/models.dart';
import 'package:aub_routine/report.dart';
import 'package:aub_routine/state.dart';
import 'package:flutter_test/flutter_test.dart';

RoutineState sampleState() {
  return RoutineState()
    ..loading = false
    ..role = Role.student
    ..section = 'A'
    ..currentUser = const AppUser(id: 'U1', username: 'student', passwordHash: '', role: 'student')
    ..departments = const [Department(id: 'D1', code: 'CSE', name: 'Computer Science')]
    ..teachers = const [
      Teacher(
          id: 'T1', name: 'Dr. Rahman', designation: '', email: '', phone: '', departmentId: 'D1'),
    ]
    ..rooms = const [
      Room(id: 'R1', code: '301', type: 'Theory', capacity: 40, building: 'A', floor: '3'),
    ]
    ..courses = const [
      Course(code: 'CSE101', title: 'Programming & Logic', credit: 3, semester: 'Fall 2026',
          departmentId: 'D1'),
    ]
    ..sessions = const [
      Session(id: 'S1', courseCode: 'CSE101', teacherId: 'T1', roomId: 'R1', day: 'Sunday',
          startTime: '08:00', endTime: '09:30', section: 'A', semester: 'Fall 2026'),
      Session(id: 'S2', courseCode: 'CSE101', teacherId: 'T1', roomId: 'R1', day: 'Monday',
          startTime: '11:00', endTime: '12:30', section: 'B', semester: 'Fall 2026'),
    ]
    ..tests = const [
      ClassTest(id: 'X1', courseCode: 'CSE101', teacherId: 'T1', roomId: 'R1', date: '2026-11-15',
          startTime: '10:00', endTime: '11:00', type: 'Quiz', section: 'A', semester: 'Fall 2026',
          notes: 'Bring <calculator>'),
    ];
}

void main() {
  final now = DateTime(2026, 12, 6, 14, 5);

  test('every report starts with the AUB letterhead', () {
    for (final kind in ReportKind.values) {
      final html = buildReportHtml(sampleState(), kind, 'TE9HTw==', now);
      expect(html, contains('data:image/png;base64,TE9HTw=='));
      expect(html, contains(university));
      expect(html, contains('Contact us:</b> +8801678664413-19'));
      expect(html, contains('Email us:</b> <a href="mailto:info@aub.ac.bd">info@aub.ac.bd</a>'));
      expect(html, contains('Bangabandhu Rd, Ashulia (Google Maps: V8WF+P4 Ashulia)'));
      expect(html, contains('size: A4 portrait'));
      expect(html, isNot(matches(RegExp('[–—]'))));
    }
  });

  test('class routine lists every day and only what this student sees', () {
    final html = buildReportHtml(sampleState(), ReportKind.classes, '', now);
    for (final day in days) {
      expect(html, contains('<h3>$day</h3>'));
    }
    expect(html, contains('08:00 AM to 09:30 AM'));
    expect(html, contains('CSE, Sec A'));
    expect(html, isNot(contains('Sec B')));
    expect(html, contains('No classes'));
    expect(html, contains('Section A, All departments'));
    expect(html, contains('Generated 06 Dec 2026, 14:05 by student'));
    expect(html, isNot(contains('Class tests and exams')));
  });

  test('test routine escapes user text', () {
    final html = buildReportHtml(sampleState(), ReportKind.tests, '', now);
    expect(html, contains('15 Nov 2026'));
    expect(html, contains('Programming &amp; Logic'));
    expect(html, contains('Note: Bring &lt;calculator&gt;'));
    expect(html, isNot(contains('<calculator>')));
    expect(html, isNot(contains('Weekly class routine')));
  });
}
