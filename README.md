<p align="center"><img src="routine_app/assets/aub_logo.png" width="120" alt="Asian University of Bangladesh logo"></p>

# AUB Class Routine Manager

An Android app for the class and test routine of **Asian University of Bangladesh**. Every
department, faculty member, room, course, class, test and account lives in a database on the
phone. A WhatsApp-style Google Drive backup keeps one encrypted copy in a hidden app folder of
your Drive, on demand or daily/weekly, and restores it on any phone after signing in.

Built with Flutter (Dart) and a small Kotlin platform channel. Package `bd.edu.aub.aub_routine`,
Android 7.0 (API 24) and newer. Download the APK from
[Releases](https://github.com/noobotos1690/AUB-Class-Routine-Manager/releases/latest).

---

## The problem

A university routine is a scheduling puzzle with many people reading the result. Every class has
to fit into a weekly grid without double-booking a faculty member, a room or a section, across
several departments, and test dates add the same puzzle by date. Coordinators need to build and
change it, teachers need their own week, and students need their section's routine. The data has
to stay private, survive a lost phone, and move to a new phone without a server to run.

## The solution

* **One Android app, four roles.** Admins, coordinators, teachers and students sign in and see
  what their role needs; coordinators are limited to their own department.
* **Rules the app enforces.** Faculty, room and same-department section clashes are refused
  before they are saved; rooms under maintenance cannot be booked; Saturday is off.
* **Data that stays private.** The database lives on the phone. Passwords are salted
  PBKDF2-HMAC-SHA256 hashes that nobody can see, and every backup or exported file is sealed with
  AES-256-GCM so it opens only with an account's username and password.
* **WhatsApp-style Google Drive backup.** One encrypted copy in a hidden app folder of the
  admin's Drive, on demand or daily/weekly in the background, restored on any phone.
* **Printable A4 routines.** The print button makes a class routine, test routine or both on
  AUB letterhead, for a printer or "Save as PDF".

## Engineering highlights

* Clash detection over time ranges, scoped by department, for classes (by day) and tests (by
  date), enforced in the business layer rather than only in the UI.
* Per-account key slots: a random data key is wrapped once per active account, so any valid
  account can open a backup and disabled accounts cannot.
* Password hashing moved from pure Dart to the platform HMAC: about 25 seconds down to about one
  second per password on a Pixel 7, with identical output (RFC 7914 test vector).
* Backups checkpoint SQLite's write-ahead log, verify the copy with `quick_check`, and upload
  with Drive's resumable API; restores validate the database before replacing the live file.
* Found on a real device and fixed: release builds crashed at launch because R8 removed the
  constructor WorkManager's database needs.

## How it evolved

| Date (2026) | Milestone |
|---|---|
| 23 Nov | First version: a Python/Kivy desktop app for the CSE department with coordinator, teacher and student dashboards, CSV storage and PDF routines, plus a first Flutter port for Android |
| 26 Nov | Sign-in and roles, multiple departments, sections A and B, Friday classes, light and dark theme |
| 2 Dec | v2.0.0, Android only: AUB logo, every department, admin-managed faculty and accounts, hidden passwords, full reset, encrypted data files and a demo database; the desktop app was retired |
| 2 Dec | v2.1.0: WhatsApp-style Google Drive backup with automatic backups, Google sign-in published for any account |
| 6 Dec | v2.2.0: printable A4 class and test routines on AUB letterhead (printer or PDF) |

**Tech stack:** Flutter and Dart, SQLite (sqflite), Kotlin, Android Credential Manager and
AuthorizationClient, Google Drive REST API v3, WorkManager, AES-256-GCM and PBKDF2
(pointycastle, javax.crypto).

---

## Screenshots

Taken on a Pixel 7 with the demo database loaded (dark theme).

| Sign in | Class routine | Test routine |
|:---:|:---:|:---:|
| <img src="docs/screenshots/login.png" width="240" alt="Sign-in screen with the AUB logo"> | <img src="docs/screenshots/routine.png" width="240" alt="Monday class routine across departments"> | <img src="docs/screenshots/tests.png" width="240" alt="Test routine grouped by date"> |
| **Departments and directory** | **Accounts** | **Google Drive backup and data** |
| <img src="docs/screenshots/manage.png" width="240" alt="Directory with six departments"> | <img src="docs/screenshots/accounts.png" width="240" alt="Account list with roles and status"> | <img src="docs/screenshots/more.png" width="240" alt="About, account, Google Drive backup and data file tools"> |

---

## What it does

| Role | Can do |
|------|--------|
| **Admin** | Everything: departments, faculty, rooms, courses, classes, tests, every account. Create admin, coordinator, teacher and student accounts. Google Drive backup and restore, export, import, erase all data. |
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
  the admin account, restores a backup from Google Drive, or imports a data file.
* **Erase everything.** More > Erase all data deletes every department, faculty member, room,
  course, class, test and every other account, keeping only the signed-in admin. Automatic
  backups are turned off first, so the backup in Google Drive is not overwritten.
* **Scheduling rules.** Classes run Sunday to Friday in six fixed 90-minute slots (08:00 to 18:20);
  Saturday is off. A faculty member or room cannot be double-booked, a section of a department
  cannot have two classes at once (section A of CSE and section A of BBA are different), rooms under
  maintenance cannot be booked, and tests cannot fall on Saturday. Records that are still in use
  cannot be deleted.
* **Print on A4.** The print button in the top bar prints what the signed-in user sees (a
  student's section, a teacher's week, a department or all departments) as a class routine, a test
  routine or both. Each page starts with the AUB letterhead: logo, phone, email and address, then
  day-by-day class tables and a dated test table. Android's print dialog sends it to any printer
  or saves it as a PDF; no extra library is needed.
* **Light, dark or system theme**, switched from the More tab.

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

## Storage and Google Drive backup

The SQLite database (`aub_routine.db`) stays in the app's private storage on the phone. Android
auto-backup is turned off for the app, so the database only leaves the phone as an encrypted
backup you asked for.

Backups work like WhatsApp's (More > **Google Drive backup**, admins only):

* **Sign in with Google.** Credential Manager picks the account; `AuthorizationClient` asks for
  one scope, `drive.appdata`: the app's own hidden folder in Drive, nothing else in your Drive.
* **Right after signing in** the app looks for a backup. If one exists it shows its date and size
  with **Restore** or **Skip**; if not, it asks **Create backup now?**
* **Back up now** runs `PRAGMA wal_checkpoint(FULL)`, closes the database, copies and checks it,
  encrypts the copy and uploads it as `backup.db` to `appDataFolder` with the Drive REST API v3
  (resumable upload, progress shown). The existing file is overwritten, so only one copy is kept.
* **Automatic backup:** Off, Daily or Weekly, run by a WorkManager `PeriodicWorkRequest`.
  **Wi-Fi only** (on by default) makes it wait for an unmetered network; it also waits for
  battery and storage not to be low, and retries network failures with backoff.
* **Restore** (also on the first screen of a new phone: **Restore from Google Drive**) downloads
  the backup, asks for a username and password stored in it, replaces the database file, deletes
  its `-wal`/`-shm` files and restarts the app.
* **Errors** stay on the backup card: no internet, Google sign-in expired (the token is cleared
  and retried once; a background run that needs consent asks you to sign in again), Google Drive
  full, phone storage full.
* **Import** and **Erase all data** switch automatic backup off, so they can never overwrite the
  backup in Drive.

The hidden folder is not visible in the Drive app. Disconnecting the app from Google Drive (Drive
settings > Manage apps) deletes the folder and the backup.

### The encrypted files

Drive backups and `.aubdb` data files (export, import, the demo) use the same key scheme:

* The content is sealed with **AES-256-GCM** under a random 256-bit data key that lives in the
  phone's database.
* The data key is stored once per **active account**, wrapped (AES-256-GCM) with a key derived
  from that account's PBKDF2 password digest. Opening a file therefore needs the username and
  password of an account inside it. Disabled and deleted accounts get no key slot.
* The only plaintext is the format name, a version, and per account a truncated SHA-256 of the
  username, the PBKDF2 salt and the iteration count. A wrong password, a different file or any
  tampering fails the GCM check. Iteration counts outside 10,000 to 5,000,000 are refused, so a
  crafted file cannot stall the phone.
* `backup.db` (format `aub-routine-backup`) holds the whole SQLite file and is written by
  [`BackupEngine.kt`](routine_app/android/app/src/main/kotlin/bd/edu/aub/aub_routine/BackupEngine.kt).
  `.aubdb` files (format `aub-routine-vault`) hold the tables as JSON and are written by
  [`vault.dart`](routine_app/lib/data/vault.dart).

### Google Drive backup setup (one time, in Google Cloud Console)

This is already done for the builds in this repository: they use the Google Cloud project
`aub-routine`, which is **In production**, so any Google account can sign in and back up. The
steps below are for setting up your own project (for example after a fork, or with a new signing
key). Without them the backup card says "Google sign-in is not set up in this build yet".

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create a project (for
   example "AUB Routine"), or pick an existing one.
2. **APIs & Services > Library**: search for **Google Drive API** and press **Enable**.
3. **Google Auth Platform** (OAuth consent screen) > **Get started**: app name "AUB Routine",
   your support email, audience **External**, contact email. Under **Data access** add the scope
   `https://www.googleapis.com/auth/drive.appdata`. It is a non-sensitive scope, so Google does not
   need to review the app (as long as you do not upload a logo). While the app is in **Testing**,
   only accounts under **Audience > Test users** can sign in, and Google lets their permission
   expire after 7 days. To allow any account, add an **Application home page** and **privacy
   policy link** on a domain you control under **Branding**, list that domain under
   **Authorized domains**, then press **Audience > Publish app**. The `aub-routine` project uses
   [noobotos1690.github.io/aub-routine-site](https://noobotos1690.github.io/aub-routine-site/)
   (source in the public repo `noobotos1690/aub-routine-site`). Publishing does not need the Play
   Store.
4. **Google Auth Platform > Clients > Create client > Android**: package name
   `bd.edu.aub.aub_routine`, and the SHA-1 of the key that signs the APK. Builds made on the
   current development PC (including the 2.0.0 release) are signed with its debug key:
   `70:CB:7E:43:07:DE:93:26:FF:12:B2:9D:0A:5A:E8:8F:0F:E5:9F:07`. To read the SHA-1 of a key:
   ```powershell
   keytool -list -v -keystore "$env:USERPROFILE\.android\debug.keystore" -alias androiddebugkey -storepass android
   ```
   When you sign with a real release key, or Google Play re-signs the app (Play App Signing), add
   one more Android client with that SHA-1 (Play Console > Test and release > App integrity).
5. **Clients > Create client > Web application** (no redirect URIs needed). Copy its **Client
   ID**, which ends in `.apps.googleusercontent.com`. Credential Manager needs it as the "server
   client ID". Do not download or store the client secret; the app never uses it.
6. Paste that Web client ID into
   [`routine_app/android/app/src/main/res/values/google_oauth.xml`](routine_app/android/app/src/main/res/values/google_oauth.xml)
   and rebuild. A client ID is not a secret and can be committed; a client secret or service
   account key must never be.
7. On the phone: More > Google Drive backup > **Sign in with Google**.

If sign-in comes back as "cancelled" without you cancelling, or logcat shows
`UNREGISTERED_ON_API_CONSOLE` or `DEVELOPER_ERROR`, the package name or SHA-1 does not match an
Android client in the same project as the Web client. "Access blocked: this app has not completed
verification" means the app is still in Testing and the account is not a test user. Changes in
the console can take a few minutes to apply.

---

## Demo database

[`demo/AUB_Routine_Demo.aubdb`](demo/AUB_Routine_Demo.aubdb) is a standalone data file that
exercises every feature: five departments (CSE, EEE, BBA, ENG, LAW), 12 faculty members, 8 rooms
(one lab under maintenance), 13 courses, 31 classes across Sunday to Friday (including Friday
classes and parallel A/B sections), 8 tests of every type (one on a Friday), and accounts for every
role.

To load it: copy the file to the phone (or to Google Drive), then sign in as an admin and use
More > Data file > **Import**, or on a fresh install use **Import a data file** on the first
screen. Import replaces all data on the phone and turns off automatic backups, so the backup in
Google Drive is not overwritten with demo data.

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
| `settings` | `key, value` (theme, change time, data key; inside Drive backups, not in `.aubdb` files) |

IDs are readable and sequential (`D-001`, `T-001`, `R-001`, `S-001`, `CT-001`, `U-001`). Times are
24-hour `HH:MM`, dates ISO `YYYY-MM-DD`.

---

## Project layout

```
routine_app/
  lib/
    main.dart              app shell: setup, sign-in, forced password change, home
    state.dart             business rules, accounts, departments, backup calls
    report.dart            A4 print report (HTML with the AUB letterhead)
    data/
      database.dart        SQLite schema, reads, writes, snapshot/restore/wipe
      models.dart          domain types and constants
      auth.dart            PBKDF2 password hashes
      vault.dart           encrypted .aubdb format
    ui/                    routine, tests, manage, more, sign-in screens, theme, logo
      backup_flow.dart     Google sign-in, backup found / create backup dialogs, restore
  android/app/
    proguard-rules.pro     keeps WorkManager's database constructor in release builds
    src/main/kotlin/.../
      MainActivity.kt      channels: file picker, PBKDF2, printing, Credential Manager sign-in, Drive consent
      BackupEngine.kt      checkpoint + snapshot, encryption, Drive REST v3, restore, schedule
      BackupWorker.kt      WorkManager job for automatic backups
    src/main/res/          AUB launcher icons (adaptive + legacy), splash logo,
                           values/google_oauth.xml (Web client ID for Google sign-in)
  assets/aub_logo.png      in-app logo
  test/                    unit tests (time rules, PBKDF2 vector, vault, print report)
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

The tests cover time and date rules, PBKDF2 against the RFC 7914 test vector, the vault (the raw
file reveals no names or hashes, it opens with an active account and with the stored key, and it
refuses wrong passwords, disabled accounts and foreign keys) and the print report (letterhead,
role filtering, escaping of user text).

Checked on a Pixel 7 (Android 17): upgrade over the previous version, setup on an empty install,
import of the demo database, sign-in for every role, coordinator limits, adding accounts and
setting passwords, forced password change, disabled accounts, scheduling clashes, export and
import of data files, and erase all.

Google Drive backup on the same phone, against a real Drive: Google sign-in and the
`drive.appdata` consent, "Create backup now?" and the first upload with progress, a second backup
overwriting the first, "Backup found" with date and size, restore (wrong password refused, right
one replaces the database and restarts the app, a change made after the backup is gone), and the
Daily WorkManager job running without UI and uploading (next run 24 hours later). Also checked
without Drive: no plaintext in the sealed file, unknown accounts refused, `-wal`/`-shm` removed on
restore, and the schedule cancelled when switched off.

Printing on a Pixel 3 emulator (Android 17) with the demo database: the print dialog opens on ISO
A4, and "Save as PDF" gives a three-page A4 PDF with the letterhead, every day of the week and the
test table. The first print after a cold start waits for Android to load WebView.

---

## License

The code is released under the [MIT License](LICENSE). The name and logo of Asian University of
Bangladesh belong to the university and are not covered by this license.
