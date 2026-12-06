// Domain types and constants shared by the database, the data file and the UI.

const String appName = 'AUB Class Routine Manager';
const String appShort = 'AUB Routine';
const String appVersion = '2.2.0';
const String university = 'Asian University of Bangladesh';
const String defaultSemester = 'Fall 2026';

const List<String> days = <String>[
  'Sunday',
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
];

const Map<String, String> dayShort = <String, String>{
  'Sunday': 'Sun',
  'Monday': 'Mon',
  'Tuesday': 'Tue',
  'Wednesday': 'Wed',
  'Thursday': 'Thu',
  'Friday': 'Fri',
  'Saturday': 'Sat',
};

const List<(String, String)> timeSlots = <(String, String)>[
  ('08:00', '09:30'),
  ('09:40', '11:10'),
  ('11:20', '12:50'),
  ('13:30', '15:00'),
  ('15:10', '16:40'),
  ('16:50', '18:20'),
];

const List<String> sections = <String>['A', 'B'];
const List<String> roomTypes = <String>['Classroom', 'Lab'];
const List<String> roomStates = <String>['Active', 'Maintenance'];
const List<String> testTypes = <String>['Class Test', 'Quiz', 'Midterm'];
const List<String> designations = <String>[
  'Professor',
  'Associate Professor',
  'Assistant Professor',
  'Senior Lecturer',
  'Lecturer',
];

class AppUser {
  const AppUser({
    required this.id,
    required this.username,
    required this.passwordHash,
    required this.role,
    this.departmentId = '',
    this.teacherId,
    this.active = true,
    this.mustChangePassword = false,
    this.lastLoginAt,
  });

  final String id;
  final String username;
  final String passwordHash;
  final String role; // student | teacher | coordinator | admin
  final String departmentId;
  final String? teacherId;
  final bool active;
  final bool mustChangePassword;
  final String? lastLoginAt;

  factory AppUser.fromRow(Map<String, Object?> row) => AppUser(
        id: row['user_id'] as String,
        username: row['username'] as String,
        passwordHash: row['password_hash'] as String,
        role: row['role'] as String,
        departmentId: row['department_id'] as String? ?? '',
        teacherId: row['teacher_id'] as String?,
        active: (row['active'] as int? ?? 1) == 1,
        mustChangePassword: (row['must_change_password'] as int? ?? 0) == 1,
        lastLoginAt: row['last_login_at'] as String?,
      );
}

class Department {
  const Department({
    required this.id,
    required this.code,
    required this.name,
    this.active = true,
  });

  final String id;
  final String code;
  final String name;
  final bool active;
}

class Teacher {
  const Teacher({
    required this.id,
    required this.name,
    required this.designation,
    required this.email,
    required this.phone,
    required this.departmentId,
  });

  final String id;
  final String name;
  final String designation;
  final String email;
  final String phone;
  final String departmentId;
}

class Room {
  const Room({
    required this.id,
    required this.code,
    required this.type,
    required this.capacity,
    required this.building,
    required this.floor,
    this.status = 'Active',
  });

  final String id;
  final String code;
  final String type;
  final int capacity;
  final String building;
  final String floor;
  final String status;

  bool get isLab => type.toLowerCase() == 'lab';
  bool get isActive => status == 'Active';
}

class Course {
  const Course({
    required this.code,
    required this.title,
    required this.credit,
    required this.semester,
    required this.departmentId,
  });

  final String code;
  final String title;
  final double credit;
  final String semester;
  final String departmentId;
}

class Session {
  const Session({
    required this.id,
    required this.courseCode,
    required this.teacherId,
    required this.roomId,
    required this.day,
    required this.startTime,
    required this.endTime,
    required this.section,
    required this.semester,
  });

  final String id;
  final String courseCode;
  final String teacherId;
  final String roomId;
  final String day;
  final String startTime;
  final String endTime;
  final String section;
  final String semester;
}

class ClassTest {
  const ClassTest({
    required this.id,
    required this.courseCode,
    required this.teacherId,
    required this.roomId,
    required this.date,
    required this.startTime,
    required this.endTime,
    required this.type,
    required this.section,
    required this.semester,
    this.notes = '',
  });

  final String id;
  final String courseCode;
  final String teacherId;
  final String roomId;
  final String date;
  final String startTime;
  final String endTime;
  final String type;
  final String section;
  final String semester;
  final String notes;
}

int minutesOf(String time) {
  final parts = time.split(':');
  return int.parse(parts[0]) * 60 + int.parse(parts[1]);
}

bool overlaps(String startA, String endA, String startB, String endB) {
  final a1 = minutesOf(startA);
  final a2 = minutesOf(endA);
  final b1 = minutesOf(startB);
  final b2 = minutesOf(endB);
  return a1 < b2 && b1 < a2;
}

String formatTime(String time) {
  try {
    final total = minutesOf(time);
    final hours = total ~/ 60;
    final minutes = total % 60;
    final suffix = hours < 12 ? 'AM' : 'PM';
    final display = hours % 12 == 0 ? 12 : hours % 12;
    return '${display.toString().padLeft(2, '0')}:${minutes.toString().padLeft(2, '0')} $suffix';
  } catch (_) {
    return time;
  }
}

String formatDate(String iso) {
  try {
    final parsed = DateTime.parse(iso);
    const months = <String>[
      'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
      'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
    ];
    return '${parsed.day.toString().padLeft(2, '0')} ${months[parsed.month - 1]} ${parsed.year}';
  } catch (_) {
    return iso;
  }
}

const Map<int, String> _weekdayNames = <int, String>{
  1: 'Monday',
  2: 'Tuesday',
  3: 'Wednesday',
  4: 'Thursday',
  5: 'Friday',
  6: 'Saturday',
  7: 'Sunday',
};

String weekdayOf(String iso) {
  try {
    final name = _weekdayNames[DateTime.parse(iso).weekday];
    return name == null ? '' : dayShort[name] ?? '';
  } catch (_) {
    return '';
  }
}

/// "02 Dec 2026, 14:05" in local time.
String formatStamp(DateTime when) {
  final local = when.toLocal();
  final iso = local.toIso8601String().substring(0, 10);
  return '${formatDate(iso)}, ${local.hour.toString().padLeft(2, '0')}:'
      '${local.minute.toString().padLeft(2, '0')}';
}

String formatSize(int bytes) {
  if (bytes < 1024) return '$bytes B';
  if (bytes < 1024 * 1024) return '${(bytes / 1024).toStringAsFixed(1)} KB';
  return '${(bytes / (1024 * 1024)).toStringAsFixed(1)} MB';
}
