import 'dart:convert';

import 'data/models.dart';
import 'state.dart';

/// Printable A4 reports. The HTML is printed by Android's WebView print adapter
/// (MainActivity.kt), so it works with any printer and with "Save as PDF".
enum ReportKind { classes, tests, both }

extension ReportKindLabel on ReportKind {
  String get label => switch (this) {
        ReportKind.classes => 'Class routine',
        ReportKind.tests => 'Test routine',
        ReportKind.both => 'Class and test routine',
      };
}

const String contactPhone = '+8801678664413-19';
const String contactEmail = 'info@aub.ac.bd';
const String contactAddress = 'Bangabandhu Rd, Ashulia';
const String contactPlusCode = 'V8WF+P4 Ashulia';

const HtmlEscape _escape = HtmlEscape();
String _e(String text) => _escape.convert(text);

/// Who the report is for, in the words the app uses on screen.
String reportScope(RoutineState state) {
  final dept = state.deptId == null
      ? 'All departments'
      : state.department(state.deptId!)?.name ?? 'All departments';
  return switch (state.role) {
    Role.student => 'Section ${state.section}, $dept',
    Role.teacher => state.teacherId == null ? dept : state.teacherName(state.teacherId!),
    Role.coordinator || Role.admin => dept,
  };
}

String buildReportHtml(RoutineState state, ReportKind kind, String logoBase64, DateTime now) {
  final out = StringBuffer();
  const semester = defaultSemester;
  final by = state.currentUser?.username;

  String section(String courseCode, String sectionCode) {
    final dept = state.deptCode(state.deptOfCourse(courseCode));
    return dept.isEmpty ? 'Sec $sectionCode' : '$dept, Sec $sectionCode';
  }

  String course(String code) =>
      '<b>${_e(code)}</b><br><span class="muted">${_e(state.courseTitle(code))}</span>';

  String time(String start, String end) => '${formatTime(start)} to ${formatTime(end)}';

  out.write('''<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>${_e(kind.label)}</title>
<style>
@page { size: A4 portrait; margin: 14mm 12mm 16mm 12mm; }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; font-family: "Roboto", "Segoe UI", Arial, sans-serif; font-size: 10pt; color: #1b1f1e; }
.head { display: flex; align-items: center; gap: 5mm; padding-bottom: 3mm; border-bottom: 1.2mm solid #0e6b54; }
.head img { width: 24mm; height: 24mm; object-fit: contain; }
.uni { font-size: 17pt; font-weight: 700; color: #0e6b54; margin-bottom: 1.5mm; }
.contact { font-size: 9.5pt; line-height: 1.5; }
.contact b { color: #0e6b54; }
.contact a { color: inherit; text-decoration: none; }
h1 { font-size: 15pt; margin: 6mm 0 1mm; }
.meta { color: #4a5552; margin-bottom: 4mm; }
h2 { font-size: 13pt; color: #0e6b54; margin: 6mm 0 1mm; }
h3 { font-size: 11pt; margin: 4mm 0 1.5mm; }
h1, h2, h3 { break-after: avoid; page-break-after: avoid; }
.day { break-inside: avoid; page-break-inside: avoid; }
table { width: 100%; border-collapse: collapse; }
thead { display: table-header-group; }
tr { break-inside: avoid; page-break-inside: avoid; }
th { background: #e3f1ec; color: #0b4f3e; text-align: left; font-size: 9pt; }
th, td { border: 0.3mm solid #b9cbc5; padding: 1.6mm 2mm; vertical-align: top; }
tbody tr:nth-child(even) td { background: #f6faf8; }
.muted { color: #5b6764; font-size: 8.5pt; }
.empty { color: #5b6764; font-style: italic; }
.foot { margin-top: 6mm; padding-top: 2mm; border-top: 0.3mm solid #b9cbc5; color: #5b6764; font-size: 8.5pt; }
</style></head><body>
<div class="head">
  <img src="data:image/png;base64,$logoBase64" alt="AUB logo">
  <div>
    <div class="uni">${_e(university)}</div>
    <div class="contact">
      <b>Contact us:</b> $contactPhone<br>
      <b>Email us:</b> <a href="mailto:$contactEmail">$contactEmail</a><br>
      <b>Address:</b> <a href="https://www.google.com/maps/search/?api=1&amp;query=V8WF%2BP4%20Ashulia">$contactAddress (Google Maps: $contactPlusCode)</a>
    </div>
  </div>
</div>
<h1>${_e(kind.label)}</h1>
<div class="meta">${_e(reportScope(state))} &nbsp;|&nbsp; ${_e(semester)} &nbsp;|&nbsp; Generated ${_e(formatStamp(now))}${by == null ? '' : ' by ${_e(by)}'}</div>
''');

  if (kind != ReportKind.tests) {
    out.write('<h2>Weekly class routine</h2>\n');
    for (final day in days) {
      final list = state.sessionsOn(day);
      out.write('<div class="day"><h3>${_e(day)}</h3>');
      if (list.isEmpty) {
        out.write('<p class="empty">No classes</p></div>\n');
        continue;
      }
      out.write('<table><thead><tr><th style="width:22%">Time</th><th>Course</th>'
          '<th style="width:15%">Section</th><th style="width:22%">Faculty</th>'
          '<th style="width:10%">Room</th></tr></thead><tbody>');
      for (final session in list) {
        out.write('<tr><td>${time(session.startTime, session.endTime)}</td>'
            '<td>${course(session.courseCode)}</td>'
            '<td>${_e(section(session.courseCode, session.section))}</td>'
            '<td>${_e(state.teacherName(session.teacherId))}</td>'
            '<td>${_e(state.roomCode(session.roomId))}</td></tr>');
      }
      out.write('</tbody></table></div>\n');
    }
  }

  if (kind != ReportKind.classes) {
    final list = state.visibleTests;
    out.write('<h2>Class tests and exams</h2>\n');
    if (list.isEmpty) {
      out.write('<p class="empty">No tests scheduled</p>\n');
    } else {
      out.write('<table><thead><tr><th style="width:24%">Date and time</th><th>Course</th>'
          '<th style="width:11%">Type</th><th style="width:12%">Section</th>'
          '<th style="width:8%">Room</th><th style="width:17%">Invigilator</th></tr></thead><tbody>');
      for (final test in list) {
        final notes = test.notes.trim().isEmpty
            ? ''
            : '<br><span class="muted">Note: ${_e(test.notes.trim())}</span>';
        out.write('<tr><td><b>${_e(formatDate(test.date))}</b> (${_e(weekdayOf(test.date))})<br>'
            '${time(test.startTime, test.endTime)}</td>'
            '<td>${course(test.courseCode)}$notes</td>'
            '<td>${_e(test.type)}</td>'
            '<td>${_e(section(test.courseCode, test.section))}</td>'
            '<td>${_e(state.roomCode(test.roomId))}</td>'
            '<td>${_e(state.teacherName(test.teacherId))}</td></tr>');
      }
      out.write('</tbody></table>\n');
    }
  }

  out.write('<div class="foot">Printed from AUB Routine $appVersion. '
      'Times may change; check the app for the latest routine.</div>\n</body></html>\n');
  return out.toString();
}
