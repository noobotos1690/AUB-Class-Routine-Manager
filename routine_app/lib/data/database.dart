import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

import 'models.dart';

/// Tables carried by the encrypted data file, in restore order.
const List<String> dataTables = <String>[
  'departments',
  'teachers',
  'rooms',
  'courses',
  'sessions',
  'tests',
  'users',
];

/// On-device SQLite store. A fresh install starts empty; the first admin is created on the
/// setup screen and everything else is added from the app or restored from a data file.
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
      onCreate: (db, version) => _createSchema(db),
      onUpgrade: (db, oldVersion, newVersion) async {
        if (oldVersion < 2) {
          await db.execute('''CREATE TABLE IF NOT EXISTS departments(
            department_id TEXT PRIMARY KEY, code TEXT NOT NULL,
            name TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1)''');
          await db.execute("INSERT OR IGNORE INTO departments VALUES('D-001','CSE','Department of Computer Science & Engineering',1)");
          await db.execute("ALTER TABLE teachers ADD COLUMN department_id TEXT NOT NULL DEFAULT 'D-001'");
          await db.execute("ALTER TABLE courses ADD COLUMN department_id TEXT NOT NULL DEFAULT 'D-001'");
        }
        if (oldVersion < 3) await _createAuthTables(db);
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
    await _createAuthTables(db);
    await db.execute('CREATE INDEX idx_sessions_day ON sessions(day)');
    await db.execute('CREATE INDEX idx_tests_date ON tests(date)');
  }

  /// Closes the connection so the native side can checkpoint, copy or replace the file.
  /// The next call reopens it.
  Future<void> close() async {
    final db = _db;
    _db = null;
    await db?.close();
  }

  Future<String> databasePath() async {
    final db = await _open();
    return db.path;
  }

  /// Every data table as plain rows, for the encrypted data file.
  Future<Map<String, List<Map<String, Object?>>>> snapshot() async {
    final db = await _open();
    return <String, List<Map<String, Object?>>>{
      for (final table in dataTables) table: await db.query(table),
    };
  }

  /// Replaces every data table with [tables]. Runs in one transaction, so a bad file
  /// leaves the current data untouched.
  Future<void> restore(Map<String, List<Map<String, Object?>>> tables) async {
    final db = await _open();
    await db.transaction((txn) async {
      for (final table in dataTables) {
        await txn.delete(table);
        for (final row in tables[table] ?? const <Map<String, Object?>>[]) {
          await txn.insert(table, row);
        }
      }
    });
  }

  /// Deletes all data except the account [keepUserId], which is detached from any department.
  Future<void> wipe(String keepUserId) async {
    final db = await _open();
    await db.transaction((txn) async {
      for (final table in dataTables) {
        await txn.delete(table,
            where: table == 'users' ? 'user_id != ?' : null,
            whereArgs: table == 'users' ? <Object?>[keepUserId] : null);
      }
      await txn.update('users', <String, Object?>{'department_id': '', 'teacher_id': null});
    });
  }

  Future<void> put(String table, Map<String, Object?> row) async {
    final db = await _open();
    await db.insert(table, row, conflictAlgorithm: ConflictAlgorithm.replace);
  }

  Future<void> remove(String table, String keyColumn, String id) async {
    final db = await _open();
    await db.delete(table, where: '$keyColumn = ?', whereArgs: <Object?>[id]);
  }

  Future<void> updateUser(String userId, Map<String, Object?> values) async {
    final db = await _open();
    await db.update('users', values, where: 'user_id = ?', whereArgs: <Object?>[userId]);
  }

  Future<List<Department>> departments() async {
    final db = await _open();
    final rows = await db.query('departments', orderBy: 'code');
    return rows
        .map((row) => Department(
              id: row['department_id'] as String,
              code: row['code'] as String,
              name: row['name'] as String,
              active: (row['active'] as int? ?? 1) == 1,
            ))
        .toList();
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
}
