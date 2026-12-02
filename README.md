<p align="center"><img src="routine_app/assets/aub_logo.png" width="120" alt="Asian University of Bangladesh logo"></p>

# AUB Class Routine Manager

An Android app for the class and test routine of **Asian University of Bangladesh**. Every
department, faculty member, room, course, class, test and account lives in a database on the
phone. Google Drive sync copies an encrypted file to Drive after every change, so the same data
can be opened on any other phone by signing in with an account from the app.

Built with Flutter (Dart) and a small Kotlin platform channel. Package `bd.edu.aub.aub_routine`,
Android 7.0 (API 24) and newer. Download the APK from
[Releases](https://github.com/noobotos1690/AUB-Class-Routine-Manager/releases/latest).

---

## Screenshots

Taken on a Pixel 7 with the demo database loaded (dark theme).

| Sign in | Class routine | Test routine |
|:---:|:---:|:---:|
| <img src="docs/screenshots/login.png" width="240" alt="Sign-in screen with the AUB logo"> | <img src="docs/screenshots/routine.png" width="240" alt="Monday class routine across departments"> | <img src="docs/screenshots/tests.png" width="240" alt="Test routine grouped by date"> |
| **Departments and directory** | **Accounts** | **Google Drive sync and data** |
| <img src="docs/screenshots/manage.png" width="240" alt="Directory with six departments"> | <img src="docs/screenshots/accounts.png" width="240" alt="Account list with roles and status"> | <img src="docs/screenshots/more.png" width="240" alt="About, account, Drive sync and data file tools"> |

---

## What it does

| Role | Can do |
|------|--------|
| **Admin** | Everything: departments, faculty, rooms, courses, classes, tests, every account. Create admin, coordinator, teacher and student accounts. Set up Drive sync, export, import, erase all data. |
| **Coordinator** | Faculty, courses, classes and tests of their own department; rooms. Create teacher and student accounts in their department and set their passwords. Locked to their department. |
| **Teacher** | Their own teaching week and invigilation duties. Change their own password. |
| **Student** | The class and test routine of their department, filtered by section A or B. |

* **All departments.** An admin adds departments (CSE, EEE, BBA, English, Law, ...). Faculty,
  courses and accounts belong to a department; rooms are shared. The department button in the top
  bar filters every tab.
* **Faculty.** Admins (and coordinators, for their department) add faculty members with
  designation, email and phone. A teacher account is linked to a faculty record.
* **Accounts and passwords.** Passwords are stored only as salted PBKDF2-HMAC-SHA256 hashes
  (600,000 iterations) and are never shown to anyone. An admin or coordinator can set a new
  password for an account they manage, but cannot see the old one; the person must choose their
  own password at the next sign-in.
* **Start empty.** A fresh install has no data and no default accounts. The first screen creates
  the admin account (or restores an existing data set from Google Drive).
* **Erase everything.** More > Erase all data deletes every department, faculty member, room,
  course, class, test and every other account, keeping only the signed-in admin. Drive sync is
  unlinked first, so the copy in Drive is not touched.
* **Scheduling rules.** Classes run Sunday to Friday in six fixed 90-minute slots (08:00 to 18:20);
  Saturday is off. A faculty member or room cannot be double-booked, a section of a department
  cannot have two classes at once (section A of CSE and section A of BBA are different), rooms under
  maintenance cannot be booked, and tests cannot fall on Saturday. Records that are still in use
  cannot be deleted.
* **Light, dark or system theme**, toggled from the top bar.

---

## Install

```powershell
cd routine_app
flutter pub get
flutter build apk --release
adb install -r build/app/outputs/flutter-apk/app-release.apk
```

The release build is signed with the debug key so `flutter run --release` works. Add a real
signing config in `routine_app/android/app/build.gradle.kts` before publishing; keystores and
`key.properties` are ignored by git.

---

## Storage and Google Drive sync

The SQLite database (`aub_routine.db`) stays in the app's private storage on the phone. Android
auto-backup is turned off for the app, so the database never leaves the phone on its own.

Sync uses Android's document picker, so Google Drive appears next to local storage. The app itself
has **no internet permission and no Google OAuth client**: the Drive app does the upload and
download, and there is no client secret to manage.

**First phone (admin):** More > Google Drive sync > **Create sync file**, pick a Drive folder and
save. After that every change is saved on the phone and then written, encrypted, to that file.
**Sync now** pulls a newer copy or pushes a local one.

**Any other phone:** on the first screen tap **Restore from Google Drive**, pick the same file and
sign in with any active account stored in it. The data is restored, the file stays linked, and
from then on the phone syncs on sign-in and after each change. To share with other people, share
the Drive file with their Google account.

Sync is last-writer-wins on the time of the latest change: whichever side changed last replaces
the other. Two phones editing offline at the same time will not merge; the later edit wins.

### The encrypted file

`.aubdb` files (sync, export and the demo) use one format, implemented in
[`routine_app/lib/data/vault.dart`](routine_app/lib/data/vault.dart):

* All tables are JSON, sealed with **AES-256-GCM** under a random 256-bit data key.
* The data key is stored once per **active account**, wrapped (AES-256-GCM) with a key derived
  from that account's PBKDF2 password digest. Opening the file therefore needs the username and
  password of an account inside it. Disabled and deleted accounts get no key slot.
* The only plaintext is the format name, a version, and per account a truncated SHA-256 of the
  username, the PBKDF2 salt and the iteration count. A wrong password, a different file or any
  tampering fails the GCM check. Iteration counts outside 10,000 to 5,000,000 are refused, so a
  crafted file cannot stall the phone.

The data key is kept in the phone's database so sync can run without asking for a password each
time. A person who once signed in on a phone keeps that phone's copy until it is erased.

---

## Demo database

[`demo/AUB_Routine_Demo.aubdb`](demo/AUB_Routine_Demo.aubdb) is a standalone data file that
exercises every feature: five departments (CSE, EEE, BBA, ENG, LAW), 12 faculty members, 8 rooms
(one lab under maintenance), 13 courses, 31 classes across Sunday to Friday (including Friday
classes and parallel A/B sections), 8 tests of every type (one on a Friday), and accounts for every
role.

To load it: copy the file to the phone (or to Google Drive), then sign in as an admin and use
More > Data file > **Import**, or on a fresh install use **Restore from Google Drive** and pick it.
Import replaces all data on the phone and unlinks Drive sync so a synced copy is not overwritten.

Each demo password is the account's role followed by `123`. These are demo credentials, not
secrets: erase the demo or import your own data before real use. They are shorter than the app's
password rule (10 characters with a letter and a digit), which applies to passwords set in the app.

| Username | Password | Role | Department | Notes |
|----------|----------|------|------------|-------|
| `admin` | `admin123` | Admin | all | |
| `cse.coord` | `coordinator123` | Coordinator | CSE | |
| `bba.coord` | `coordinator123` | Coordinator | BBA | |
| `t.tanvir` | `teacher123` | Teacher | CSE | linked to Md. Tanvir Hasan |
| `t.kamrul` | `teacher123` | Teacher | EEE | linked to Dr. Kamrul Hasan |
| `s.cse` | `student123` | Student | CSE | |
| `s.eee` | `student123` | Student | EEE | must choose a new password at first sign-in |
| `s.former` | `student123` | Student | LAW | disabled, cannot sign in or unlock the file |

Rebuild it with `dart run tool/make_demo_db.dart` from `routine_app/`. The generator checks the
data against the app's scheduling rules before sealing it.

---

## Data model

| Table | Columns |
|-------|---------|
| `departments` | `department_id, code, name, active` |
| `teachers` | `teacher_id, name, designation, email, phone, department_id` |
| `rooms` | `room_id, room_code, room_type, capacity, building, floor, status` |
| `courses` | `course_code, title, credit, semester, department_id` |
| `sessions` | `session_id, course_code, teacher_id, room_id, day, start_time, end_time, section, semester` |
| `tests` | `test_id, course_code, teacher_id, room_id, date, start_time, end_time, test_type, section, semester, notes` |
| `users` | `user_id, username, password_hash, role, department_id, teacher_id, active, must_change_password, last_login_at` |
| `settings` | `key, value` (theme, sync link, change time, data key; not synced) |

IDs are readable and sequential (`D-001`, `T-001`, `R-001`, `S-001`, `CT-001`, `U-001`). Times are
24-hour `HH:MM`, dates ISO `YYYY-MM-DD`.

---

## Project layout

```
routine_app/
  lib/
    main.dart              app shell: setup, sign-in, forced password change, home
    state.dart             business rules, accounts, departments, sync
    data/
      database.dart        SQLite schema, reads, writes, snapshot/restore/wipe
      models.dart          domain types and constants
      auth.dart            PBKDF2 password hashes
      vault.dart           encrypted .aubdb format
    ui/                    routine, tests, manage, more, sign-in screens, theme, logo
  android/app/src/main/
    kotlin/.../MainActivity.kt   document picker, file I/O, PBKDF2 (platform HMAC)
    res/                   AUB launcher icons (adaptive + legacy), splash logo
  assets/aub_logo.png      in-app logo
  test/                    unit tests (time rules, PBKDF2 vector, vault)
  tool/make_demo_db.dart   builds demo/AUB_Routine_Demo.aubdb
demo/AUB_Routine_Demo.aubdb
```

Password hashing runs on the Android side because 600,000 PBKDF2 iterations take about 25 seconds
in pure Dart on a Pixel 7 and about a second with the platform HMAC. Both produce the same output;
the Dart version is used by the tests and the demo generator.

---

## Testing

```powershell
cd routine_app
flutter analyze
flutter test
```

The tests cover time and date rules, PBKDF2 against the RFC 7914 test vector, and the vault:
the raw file reveals no names or hashes, it opens with an active account and with the stored key,
and it refuses wrong passwords, disabled accounts and foreign keys.

Checked on a Pixel 7 (Android 17): upgrade over the previous version, setup on an empty install,
import of the demo database, sign-in for every role, coordinator limits, adding accounts and
setting passwords, forced password change, disabled accounts, scheduling clashes, creating a sync
file in Google Drive, automatic upload after a change, restoring on a cleared install from Drive,
and erase all followed by a restore.
