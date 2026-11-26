import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

import 'auth.dart';
import 'models.dart';

/// Offline SQLite store. The schema mirrors the desktop CSV tables one-to-one, so the
/// same ids and relationships survive a move between platforms.
class AppDatabase {
  AppDatabase._();

  static final AppDatabase instance = AppDatabase._();
  static const int _version = 4;
  Database? _db;

  Future<Database> _open() async {
    final existing = _db;
    if (existing != null) return existing;

    final directory = await getDatabasesPath();
    final database = await openDatabase(
      p.join(directory, 'aub_routine.db'),
      version: _version,
      onCreate: (db, version) async {
        await _createSchema(db);
        await _createAuthTables(db);
        await _seed(db);
        await _seedUsers(db);
      },
      onUpgrade: (db, oldVersion, newVersion) async {
        if (oldVersion < 2) {
          await db.execute('''CREATE TABLE IF NOT EXISTS departments(
            department_id TEXT PRIMARY KEY, code TEXT NOT NULL,
            name TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1)''');
          await db.execute("INSERT OR IGNORE INTO departments VALUES('D-001','CSE','Department of Computer Science & Engineering',1)");
          await db.execute("INSERT OR IGNORE INTO departments VALUES('D-002','EEE','Department of Electrical & Electronic Engineering',1)");
          await db.execute("ALTER TABLE teachers ADD COLUMN department_id TEXT NOT NULL DEFAULT 'D-001'");
          await db.execute("ALTER TABLE courses ADD COLUMN department_id TEXT NOT NULL DEFAULT 'D-001'");
        }
        if (oldVersion < 3) {
          await _createAuthTables(db);
          await _seedUsers(db);
        }
        if (oldVersion < 4) {
          // Rotate the demo credentials and clear the forced-change flag.
          await db.delete('users');
          await _seedUsers(db);
        }
      },
    );
    _db = database;
    return database;
  }

  Future<void> _createAuthTables(DatabaseExecutor db) async {
    await db.execute('''
      CREATE TABLE IF NOT EXISTS users(
        user_id TEXT PRIMARY KEY,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL,
        department_id TEXT NOT NULL DEFAULT 'D-001',
        teacher_id TEXT,
        active INTEGER NOT NULL DEFAULT 1,
        must_change_password INTEGER NOT NULL DEFAULT 0,
        last_login_at TEXT
      )
    ''');
    await db.execute('CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)');
  }

  Future<void> _createSchema(Database db) async {
    await db.execute('''
      CREATE TABLE departments(
        department_id TEXT PRIMARY KEY,
        code TEXT NOT NULL,
        name TEXT NOT NULL,
        active INTEGER NOT NULL DEFAULT 1
      )
    ''');
    await db.execute('''
      CREATE TABLE teachers(
        teacher_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        designation TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT NOT NULL,
        department_id TEXT NOT NULL DEFAULT 'D-001'
      )
    ''');
    await db.execute('''
      CREATE TABLE rooms(
        room_id TEXT PRIMARY KEY,
        room_code TEXT NOT NULL UNIQUE,
        room_type TEXT NOT NULL,
        capacity INTEGER NOT NULL,
        building TEXT NOT NULL,
        floor TEXT NOT NULL,
        status TEXT NOT NULL
      )
    ''');
    await db.execute('''
      CREATE TABLE courses(
        course_code TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        credit REAL NOT NULL,
        semester TEXT NOT NULL,
        department_id TEXT NOT NULL DEFAULT 'D-001'
      )
    ''');
    await db.execute('''
      CREATE TABLE sessions(
        session_id TEXT PRIMARY KEY,
        course_code TEXT NOT NULL,
        teacher_id TEXT NOT NULL,
        room_id TEXT NOT NULL,
        day TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        section TEXT NOT NULL,
        semester TEXT NOT NULL
      )
    ''');
    await db.execute('''
      CREATE TABLE tests(
        test_id TEXT PRIMARY KEY,
        course_code TEXT NOT NULL,
        teacher_id TEXT NOT NULL,
        room_id TEXT NOT NULL,
        date TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        test_type TEXT NOT NULL,
        section TEXT NOT NULL,
        semester TEXT NOT NULL,
        notes TEXT NOT NULL DEFAULT ''
      )
    ''');
    await db.execute('''
      CREATE TABLE users(
        user_id TEXT PRIMARY KEY,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL,
        department_id TEXT NOT NULL DEFAULT 'D-001',
        teacher_id TEXT,
        active INTEGER NOT NULL DEFAULT 1,
        must_change_password INTEGER NOT NULL DEFAULT 0,
        last_login_at TEXT
      )
    ''');
    await db.execute('CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)');
    await db.execute('CREATE INDEX idx_sessions_day ON sessions(day)');
    await db.execute('CREATE INDEX idx_tests_date ON tests(date)');
  }

  Future<String> databasePath() async {
    final db = await _open();
    return db.path;
  }

  Future<void> reset() async {
    final db = await _open();
    await db.transaction((txn) async {
      for (final table in <String>['tests', 'sessions', 'courses', 'rooms', 'teachers']) {
        await txn.delete(table);
      }
      await _seed(txn);
    });
  }

  // -- reads -------------------------------------------------------------

  Future<List<Teacher>> teachers() async {
    final db = await _open();
    final rows = await db.query('teachers', orderBy: 'teacher_id');
    return rows
        .map((row) => Teacher(
              id: row['teacher_id'] as String,
              name: row['name'] as String,
              designation: row['designation'] as String,
              email: row['email'] as String,
              phone: row['phone'] as String,
              departmentId: row['department_id'] as String,
            ))
        .toList();
  }

  Future<List<Room>> rooms() async {
    final db = await _open();
    final rows = await db.query('rooms', orderBy: 'room_code');
    return rows
        .map((row) => Room(
              id: row['room_id'] as String,
              code: row['room_code'] as String,
              type: row['room_type'] as String,
              capacity: row['capacity'] as int,
              building: row['building'] as String,
              floor: row['floor'] as String,
              status: row['status'] as String,
            ))
        .toList();
  }

  Future<List<Course>> courses() async {
    final db = await _open();
    final rows = await db.query('courses', orderBy: 'course_code');
    return rows
        .map((row) => Course(
              code: row['course_code'] as String,
              title: row['title'] as String,
              credit: (row['credit'] as num).toDouble(),
              semester: row['semester'] as String,
              departmentId: row['department_id'] as String,
            ))
        .toList();
  }

  Future<List<Session>> sessions() async {
    final db = await _open();
    final rows = await db.query('sessions', orderBy: 'day, start_time');
    return rows
        .map((row) => Session(
              id: row['session_id'] as String,
              courseCode: row['course_code'] as String,
              teacherId: row['teacher_id'] as String,
              roomId: row['room_id'] as String,
              day: row['day'] as String,
              startTime: row['start_time'] as String,
              endTime: row['end_time'] as String,
              section: row['section'] as String,
              semester: row['semester'] as String,
            ))
        .toList();
  }

  Future<List<ClassTest>> tests() async {
    final db = await _open();
    final rows = await db.query('tests', orderBy: 'date, start_time');
    return rows
        .map((row) => ClassTest(
              id: row['test_id'] as String,
              courseCode: row['course_code'] as String,
              teacherId: row['teacher_id'] as String,
              roomId: row['room_id'] as String,
              date: row['date'] as String,
              startTime: row['start_time'] as String,
              endTime: row['end_time'] as String,
              type: row['test_type'] as String,
              section: row['section'] as String,
              semester: row['semester'] as String,
              notes: row['notes'] as String? ?? '',
            ))
        .toList();
  }

  // -- writes ------------------------------------------------------------

  Future<void> insertTeacher(Teacher teacher) async {
    final db = await _open();
    await db.insert('teachers', <String, Object?>{
      'teacher_id': teacher.id,
      'name': teacher.name,
      'designation': teacher.designation,
      'email': teacher.email,
      'phone': teacher.phone,
      'department_id': teacher.departmentId,
    }, conflictAlgorithm: ConflictAlgorithm.replace);
  }

  Future<void> deleteTeacher(String id) async {
    final db = await _open();
    await db.delete('teachers', where: 'teacher_id = ?', whereArgs: <Object?>[id]);
  }

  Future<void> insertRoom(Room room) async {
    final db = await _open();
    await db.insert('rooms', <String, Object?>{
      'room_id': room.id,
      'room_code': room.code,
      'room_type': room.type,
      'capacity': room.capacity,
      'building': room.building,
      'floor': room.floor,
      'status': room.status,
    }, conflictAlgorithm: ConflictAlgorithm.replace);
  }

  Future<void> deleteRoom(String id) async {
    final db = await _open();
    await db.delete('rooms', where: 'room_id = ?', whereArgs: <Object?>[id]);
  }

  Future<void> insertCourse(Course course) async {
    final db = await _open();
    await db.insert('courses', <String, Object?>{
      'course_code': course.code,
      'title': course.title,
      'credit': course.credit,
      'semester': course.semester,
      'department_id': course.departmentId,
    }, conflictAlgorithm: ConflictAlgorithm.replace);
  }

  Future<void> deleteCourse(String code) async {
    final db = await _open();
    await db.delete('courses', where: 'course_code = ?', whereArgs: <Object?>[code]);
  }

  Future<void> insertSession(Session session) async {
    final db = await _open();
    await db.insert('sessions', <String, Object?>{
      'session_id': session.id,
      'course_code': session.courseCode,
      'teacher_id': session.teacherId,
      'room_id': session.roomId,
      'day': session.day,
      'start_time': session.startTime,
      'end_time': session.endTime,
      'section': session.section,
      'semester': session.semester,
    }, conflictAlgorithm: ConflictAlgorithm.replace);
  }

  Future<void> deleteSession(String id) async {
    final db = await _open();
    await db.delete('sessions', where: 'session_id = ?', whereArgs: <Object?>[id]);
  }

  Future<void> insertTest(ClassTest test) async {
    final db = await _open();
    await db.insert('tests', <String, Object?>{
      'test_id': test.id,
      'course_code': test.courseCode,
      'teacher_id': test.teacherId,
      'room_id': test.roomId,
      'date': test.date,
      'start_time': test.startTime,
      'end_time': test.endTime,
      'test_type': test.type,
      'section': test.section,
      'semester': test.semester,
      'notes': test.notes,
    }, conflictAlgorithm: ConflictAlgorithm.replace);
  }

  Future<void> deleteTest(String id) async {
    final db = await _open();
    await db.delete('tests', where: 'test_id = ?', whereArgs: <Object?>[id]);
  }

  // -- seed --------------------------------------------------------------

  Future<void> _seed(DatabaseExecutor db) async {
    const teacherRows = <(String, String, String, String)>[
      ('Dr. Md. Rafiqul Islam', 'Professor', 'rafiqul.islam@aub.edu.bd', '01711-240 318'),
      ('Dr. Shahida Akter', 'Associate Professor', 'shahida.akter@aub.edu.bd', '01812-556 904'),
      ('Md. Tanvir Hasan', 'Assistant Professor', 'tanvir.hasan@aub.edu.bd', '01911-773 240'),
      ('Farhana Yasmin', 'Senior Lecturer', 'farhana.yasmin@aub.edu.bd', '01611-908 452'),
      ('Md. Arif Hossain', 'Lecturer', 'arif.hossain@aub.edu.bd', '01521-330 768'),
      ('Nusrat Jahan', 'Lecturer', 'nusrat.jahan@aub.edu.bd', '01733-615 204'),
      ('Dr. Kamrul Hasan', 'Professor', 'kamrul.hasan@aub.edu.bd', '01711-882 517'),
      ('Sabrina Chowdhury', 'Lecturer', 'sabrina.chowdhury@aub.edu.bd', '01922-447 130'),
    ];
    const roomRows = <(String, String, int, String, String, String)>[
      ('C-201', 'Classroom', 45, 'Main Building', '2nd Floor', 'Active'),
      ('C-202', 'Classroom', 45, 'Main Building', '2nd Floor', 'Active'),
      ('C-203', 'Classroom', 40, 'Main Building', '2nd Floor', 'Active'),
      ('C-301', 'Classroom', 50, 'Main Building', '3rd Floor', 'Active'),
      ('LAB-1', 'Lab', 30, 'IT Building', '1st Floor', 'Active'),
      ('LAB-2', 'Lab', 30, 'IT Building', '1st Floor', 'Active'),
      ('LAB-3', 'Lab', 25, 'IT Building', '2nd Floor', 'Maintenance'),
    ];
    const courseRows = <(String, String)>[
      ('CSE 101', 'Introduction to Computer Science'),
      ('CSE 102', 'Structured Programming Language'),
      ('CSE 201', 'Data Structures'),
      ('CSE 203', 'Object Oriented Programming'),
      ('CSE 301', 'Database Management Systems'),
      ('CSE 303', 'Operating Systems'),
      ('CSE 305', 'Computer Networks'),
      ('CSE 307', 'Software Engineering'),
      ('CSE 401', 'Machine Learning'),
      ('CSE 403', 'Compiler Design'),
      ('EEE 101', 'Circuit Theory'),
      ('EEE 201', 'Electronics'),
      ('EEE 301', 'Signals and Systems'),
    ];
    // day, slot index, course, teacher index (0-based), room index, section
    const grid = <(String, int, String, int, int, String)>[
      ('Sunday', 0, 'CSE 201', 2, 0, 'B'),
      ('Sunday', 1, 'CSE 101', 3, 2, 'A'),
      ('Sunday', 2, 'CSE 305', 4, 3, 'B'),
      ('Sunday', 3, 'CSE 303', 1, 1, 'B'),
      ('Sunday', 4, 'CSE 403', 7, 3, 'B'),
      ('Sunday', 5, 'CSE 102', 5, 4, 'A'),
      ('Monday', 0, 'CSE 301', 0, 1, 'B'),
      ('Monday', 1, 'CSE 203', 2, 0, 'B'),
      ('Monday', 2, 'CSE 307', 6, 2, 'B'),
      ('Monday', 2, 'CSE 403', 7, 3, 'B'),
      ('Monday', 3, 'CSE 401', 6, 3, 'B'),
      ('Monday', 4, 'CSE 101', 3, 2, 'A'),
      ('Monday', 5, 'CSE 201', 2, 0, 'B'),
      ('Tuesday', 0, 'CSE 101', 3, 2, 'A'),
      ('Tuesday', 1, 'CSE 303', 1, 1, 'B'),
      ('Tuesday', 1, 'CSE 201', 2, 0, 'B'),
      ('Tuesday', 2, 'CSE 102', 5, 5, 'A'),
      ('Tuesday', 3, 'CSE 307', 6, 2, 'B'),
      ('Tuesday', 4, 'CSE 403', 7, 3, 'B'),
      ('Tuesday', 5, 'CSE 305', 4, 3, 'B'),
      ('Wednesday', 0, 'CSE 305', 4, 3, 'B'),
      ('Wednesday', 1, 'CSE 102', 5, 4, 'A'),
      ('Wednesday', 2, 'CSE 401', 6, 0, 'B'),
      ('Wednesday', 3, 'CSE 203', 2, 0, 'B'),
      ('Wednesday', 3, 'CSE 101', 3, 3, 'A'),
      ('Wednesday', 4, 'CSE 307', 6, 2, 'B'),
      ('Wednesday', 5, 'CSE 301', 0, 1, 'B'),
      ('Thursday', 0, 'CSE 203', 2, 5, 'B'),
      ('Thursday', 1, 'CSE 301', 0, 1, 'B'),
      ('Thursday', 2, 'CSE 101', 3, 2, 'A'),
      ('Thursday', 3, 'CSE 305', 4, 4, 'B'),
      ('Thursday', 4, 'CSE 401', 6, 5, 'B'),
      ('Thursday', 5, 'CSE 403', 7, 3, 'B'),
    ];

    final batch = db.batch();
    batch.insert('departments', <String, Object?>{'department_id': 'D-001', 'code': 'CSE',
        'name': 'Department of Computer Science & Engineering', 'active': 1});
    batch.insert('departments', <String, Object?>{'department_id': 'D-002', 'code': 'EEE',
        'name': 'Department of Electrical & Electronic Engineering', 'active': 1});
    for (var i = 0; i < teacherRows.length; i++) {
      final (name, designation, email, phone) = teacherRows[i];
      batch.insert('teachers', <String, Object?>{
        'teacher_id': 'T-${(i + 1).toString().padLeft(3, '0')}',
        'name': name,
        'designation': designation,
        'email': email,
        'phone': phone,
        'department_id': 'D-001',
      });
    }
    for (var i = 0; i < roomRows.length; i++) {
      final (code, type, capacity, building, floor, status) = roomRows[i];
      batch.insert('rooms', <String, Object?>{
        'room_id': 'R-${(i + 1).toString().padLeft(3, '0')}',
        'room_code': code,
        'room_type': type,
        'capacity': capacity,
        'building': building,
        'floor': floor,
        'status': status,
      });
    }
    for (final (code, title) in courseRows) {
      batch.insert('courses', <String, Object?>{
        'course_code': code,
        'title': title,
        'credit': 3.0,
        'semester': defaultSemester,
        'department_id': code.startsWith('EEE') ? 'D-002' : 'D-001',
      });
    }
    for (var i = 0; i < grid.length; i++) {
      final (day, slot, course, teacher, room, section) = grid[i];
      final (start, end) = timeSlots[slot];
      batch.insert('sessions', <String, Object?>{
        'session_id': 'S-${(i + 1).toString().padLeft(3, '0')}',
        'course_code': course,
        'teacher_id': 'T-${(teacher + 1).toString().padLeft(3, '0')}',
        'room_id': 'R-${(room + 1).toString().padLeft(3, '0')}',
        'day': day,
        'start_time': start,
        'end_time': end,
        'section': section,
        'semester': defaultSemester,
      });
    }

    final upcoming = _upcomingSunday();
    final plans = <(int, String, int, int, String, String, String, String, String)>[
      (0, 'CSE 201', 2, 0, '10:00', '11:00', 'Class Test', 'B', 'Chapter 1-4: Arrays, linked lists, stacks'),
      (0, 'CSE 301', 0, 1, '14:00', '14:45', 'Quiz', 'B', 'SQL joins and normalization'),
      (1, 'CSE 305', 4, 4, '11:30', '12:30', 'Class Test', 'B', 'OSI model and subnetting'),
      (2, 'CSE 101', 3, 2, '09:00', '10:00', 'Class Test', 'A', 'Number systems and logic gates'),
      (3, 'CSE 307', 6, 2, '15:00', '16:30', 'Midterm', 'B', 'Requirement engineering + UML'),
    ];
    for (var i = 0; i < plans.length; i++) {
      final (offset, course, teacher, room, start, end, kind, section, notes) = plans[i];
      final date = upcoming.add(Duration(days: offset));
      batch.insert('tests', <String, Object?>{
        'test_id': 'CT-${(i + 1).toString().padLeft(3, '0')}',
        'course_code': course,
        'teacher_id': 'T-${(teacher + 1).toString().padLeft(3, '0')}',
        'room_id': 'R-${(room + 1).toString().padLeft(3, '0')}',
        'date': _iso(date),
        'start_time': start,
        'end_time': end,
        'test_type': kind,
        'section': section,
        'semester': defaultSemester,
        'notes': notes,
      });
    }
    await batch.commit(noResult: true);
  }

  // -- auth ---------------------------------------------------------------

  Future<List<AppUser>> users() async {
    final db = await _open();
    final rows = await db.query('users', orderBy: 'username');
    return rows.map(AppUser.fromRow).toList();
  }

  Future<AppUser?> userByName(String username) async {
    final db = await _open();
    final rows = await db.query('users',
        where: 'username = ?', whereArgs: <Object?>[username.trim()]);
    return rows.isEmpty ? null : AppUser.fromRow(rows.first);
  }

  Future<void> touchLogin(String userId) async {
    final db = await _open();
    await db.update('users', <String, Object?>{'last_login_at': DateTime.now().toIso8601String()},
        where: 'user_id = ?', whereArgs: <Object?>[userId]);
  }

  Future<void> changePassword(String userId, String hash) async {
    final db = await _open();
    await db.update('users',
        <String, Object?>{'password_hash': hash, 'must_change_password': 0},
        where: 'user_id = ?', whereArgs: <Object?>[userId]);
  }

  Future<String?> setting(String key) async {
    final db = await _open();
    final rows = await db.query('settings', where: 'key = ?', whereArgs: <Object?>[key]);
    return rows.isEmpty ? null : rows.first['value'] as String?;
  }

  Future<void> setSetting(String key, String value) async {
    final db = await _open();
    await db.insert('settings', <String, Object?>{'key': key, 'value': value},
        conflictAlgorithm: ConflictAlgorithm.replace);
  }

  /// Temporary demo accounts — replace with real credentials before sharing.
  /// Passwords live only here so they are easy to rotate; nothing ships as a
  /// "known default" beyond this dev seed.
  Future<void> _seedUsers(DatabaseExecutor db) async {
    final existing = await db.query('users', limit: 1);
    if (existing.isNotEmpty) return;
    final specs = <(String, String, String, String, String, String)>[
      ('U-001', 'admin', 'admin123', 'admin', 'D-001', ''),
      ('U-002', 'teacher', 'teacher123', 'teacher', 'D-001', 'T-003'),
      ('U-003', 'student', 'student123', 'student', 'D-001', ''),
    ];
    final batch = db.batch();
    for (final (id, username, password, role, dept, teacher) in specs) {
      batch.insert('users', <String, Object?>{
        'user_id': id,
        'username': username,
        'password_hash': hashPassword(password),
        'role': role,
        'department_id': dept,
        'teacher_id': teacher.isEmpty ? null : teacher,
        'active': 1,
        'must_change_password': 1,
      });
    }
    await batch.commit(noResult: true);
  }

  static DateTime _upcomingSunday() {
    final today = DateTime.now();
    final delta = (7 - today.weekday) % 7;
    return DateTime(today.year, today.month, today.day).add(Duration(days: delta));
  }

  static String _iso(DateTime date) =>
      '${date.year.toString().padLeft(4, '0')}-${date.month.toString().padLeft(2, '0')}-${date.day.toString().padLeft(2, '0')}';
}
