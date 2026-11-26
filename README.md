# AUB Class Routine Manager

A desktop class-routine manager for the **Department of Computer Science & Engineering** at
**Asian University of Bangladesh**. Three role-based dashboards — Course Coordinator, Teacher and
Student — share one CSV database and produce print-ready PDF routines.

Built with Python 3, [Kivy](https://kivy.org) 2.3.1 and [fpdf2](https://py-pdf.github.io/fpdf2/) 2.9.

![Weekly class routine](docs/screenshots/weekly-routine.png)

---

## What it does

| Role | Capabilities |
|------|--------------|
| **Course Coordinator** | Add/edit/delete teachers, rooms and courses · schedule classes on a Sunday–Friday grid · edit or delete any session · view any teacher's week · live room availability with occupancy state · scoped to their department |
| **Teacher** | Pick a teacher profile · see the personal teaching week · add/edit/delete class tests · view the consolidated test routine (all or only mine) |
| **Student** | Filter by section · read the weekly class routine · read the test routine · download the class routine, the test routine or both as PDF |

Everything is persisted immediately to five UTF-8 CSV files, so closing and reopening the app restores
the exact state. A first run seeds a realistic demo semester that can be edited or deleted.

---

## Screenshots

| | |
|---|---|
| **Role selection**<br>![Welcome](docs/screenshots/welcome.png) | **Coordinator overview**<br>![Overview](docs/screenshots/coordinator-overview.png) |
| **Live room status**<br>![Room status](docs/screenshots/room-status.png) | **Schedule a class**<br>![Modal](docs/screenshots/schedule-class-modal.png) |
| **Student class routine**<br>![Student](docs/screenshots/student-routine.png) | **Test routine**<br>![Tests](docs/screenshots/test-routine.png) |

---

## Quick start

### Requirements

* Windows 10/11, macOS or Linux with a desktop session
* Python **3.10–3.13** (64-bit). The repo was developed and tested on Python 3.12.2.
* Kivy 2.3.1 wheels (bundled SDL2 on Windows) and fpdf2 ≥ 2.9

### Windows installer (recommended, no Python required)

Run **`installer_output\AUB_Class_Routine_Manager_Setup.exe`** (28 MB). It bundles Python, Kivy and
fpdf2, so nothing else has to be installed.

* Installs per-user to `C:\Users\<you>\AppData\Local\Programs\AUB Class Routine Manager` — no
  administrator prompt.
* Creates a **desktop shortcut** (checked by default) and a **Start Menu** entry.
* Registers a normal uninstaller: **Settings → Apps → Installed apps → AUB Class Routine Manager →
  Uninstall** (or Control Panel → Programs and Features). The uninstaller can also delete your CSV
  data if you confirm.
* First launch writes the CSV database to `%LOCALAPPDATA%\AUB Class Routine Manager\data` and PDFs
  to `...\exports`, so the Program folder can stay read-only.
* Unattended install: `AUB_Class_Routine_Manager_Setup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART`.
* Portable use: put an empty `portable.txt` next to the installed `.exe` and the app will keep its
  `data/` and `exports/` beside the executable instead.

> The build is not code-signed, so Windows SmartScreen may show "Windows protected your PC" the first
> time. Choose **More info → Run anyway**. Sign the setup with an Authenticode certificate before
> distributing it publicly.

### Run from source (developers)

```bat
setup.bat    :: creates .venv and installs requirements
run.bat      :: launches the app
```

### Manual install (any OS)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

On first launch the app writes `data/*.csv` with the demo semester and opens the role chooser.
Delete the `data` folder to start from an empty database (headers are recreated automatically).

---

## Android app

`routine_app/` is a standalone Flutter app for the same routine: no PC, no network, no account. It
reimplements the rules below against on-device SQLite and seeds the same demo semester, so the phone
works on its own instead of acting as a companion to the desktop app.

```bash
cd routine_app
flutter pub get
flutter build apk --release
adb install -r build/app/outputs/flutter-apk/app-release.apk
```

The APK is written to `routine_app/build/app/outputs/flutter-apk/` (minSdk 24, Android 7.0). Data
lives in `aub_routine.db` inside the app's private directory,
`/data/data/bd.edu.aub.aub_routine/databases/`, and is never uploaded anywhere; **More → Reset to
demo data** restores the seeded semester.

See [`docs/ROUTINE_APP.md`](docs/ROUTINE_APP.md) for the schema, validation rules, screens and what
has been verified on a device.

---

## Project layout

```
AUB Class Routine Manager/
├── main.py                  # window configuration + entry point
├── requirements.txt
├── setup.bat / run.bat
├── aub_routine/
│   ├── config.py            # constants, days, slots, paths
│   ├── models.py            # dataclasses mirroring the CSV schema
│   ├── storage.py           # CSV tables, atomic writes, seeding, load issues
│   ├── seed.py              # conflict-free demo semester
│   ├── services.py          # validation, conflicts, CRUD, room status
│   ├── pdf_export.py        # fpdf2 documents (class + test routine)
│   └── ui/
│       ├── theme.py         # colours, spacing, typography, font registration
│       ├── icons.py         # vector icons drawn with Kivy canvas
│       ├── widgets.py       # cards, buttons, fields, tables, toasts
│       ├── modals.py        # picker, form and confirmation dialogs
│       ├── timetable.py     # shared weekly grid + slot bar
│       ├── screens.py       # welcome + three dashboard shells
│       └── panels/          # coordinator / teacher / student panels
├── data/                    # CSV database (created/seeded on first run)
├── exports/                 # generated PDFs
├── build_installer.bat      # freeze + compile the Windows setup
├── installer/
│   └── installer.iss        # Inno Setup definition (shortcuts, uninstall entry)
├── installer_output/        # compiled setup executable
├── assets/                  # app icon (.png/.ico)
├── docs/                    # screenshots + reference-repo research
├── tests/                   # unit tests
└── tools/                   # screenshot harness, flow test, installer build
```

---

## Data model

All data lives in `data/` (override with `AUB_DATA_DIR`). Exports go to `exports/`
(override with `AUB_EXPORT_DIR`).

| File | Columns |
|------|---------|
| `departments.csv` | `department_id, code, name, active` |
| `teachers.csv` | `teacher_id, name, designation, email, phone, department_id` |
| `rooms.csv` | `room_id, room_code, room_type, capacity, building, floor, status` |
| `courses.csv` | `course_code, title, credit, semester, department_id` |
| `roles.csv` | `role_id, name, base_dashboard, permissions, is_builtin` |
| `users.csv` | `user_id, username, password_hash, role_id, department_id, teacher_id, active, must_change_password, created_at, last_login_at` |
| `schedules.csv` | `session_id, course_code, teacher_id, room_id, day, start_time, end_time, section, semester` |
| `tests.csv` | `test_id, course_code, teacher_id, room_id, date, start_time, end_time, test_type, section, semester, notes` |

Notes:

* IDs are human-readable (`T-001`, `R-001`, `S-001`, `CT-001`) and generated sequentially.
* Times are 24-hour `HH:MM`; dates are ISO `YYYY-MM-DD`.
* Writes go to a temporary file and are swapped in with `os.replace`, so a crash cannot leave a
  half-written CSV. Files remain editable in Excel; a reload button in the sidebar re-reads them.
* Rows with bad values or duplicate IDs are skipped and reported rather than crashing the app.
  UTF-8 BOMs and Windows-1252 files are accepted.

### Business rules enforced by the service layer

* Classes run **Sunday–Friday** in one of six 90-minute slots (08:00 → 18:20); Saturday is the only off day.
* A teacher cannot be double-booked, and a room cannot host two classes in the same slot.
* Rooms marked **Maintenance** are excluded from scheduling; tests may fall on Friday but not Saturday.
* A test cannot clash with another test in the same room or for the same invigilator on that date.
* Teachers, rooms and courses that are still referenced cannot be deleted — the dialog explains what
  must be reassigned first.
* Emails, capacities, credits, time ranges and required fields are validated with field-level error
  messages. The dialog stays open and keeps the user's input when validation fails.

---

## PDF export

Both documents are vector PDFs drawn with fpdf2, not screenshots:

* **Class Routine** — A4 landscape timetable, semester/section metadata, course code + title +
  teacher + room per cell, section badges, parallel-section cells, generated timestamp, page footer.
* **Test Routine** — A4 portrait table with date, time, course, type, section, room and invigilator,
  colour-coded test types, a student checklist, and automatic page breaks that repeat the header.

Exports are named `AUB_Class_Routine_<scope>_<timestamp>.pdf` and
`AUB_Test_Routine_<scope>_<timestamp>.pdf`; the success toast offers **Open**. Sample outputs are in
`exports/`.

Unicode text is rendered with Segoe UI (Windows) or DejaVu Sans (Linux/macOS) when available, falling
back to Helvetica. Names in non-Latin scripts need a shaped font such as Nirmala UI plus HarfBuzz
support in fpdf2 — see *Limitations*.

---

## Testing

```bash
.venv\Scripts\python.exe -m unittest discover -s tests -v   # 36 unit tests
.venv\Scripts\python.exe tools\flow_test.py                 # 20 end-to-end UI checks
.venv\Scripts\python.exe tools\smoke_ui.py                  # screenshots every screen into _shots/
```

* `tests/test_core.py` covers seeding, CSV round-trips, malformed/duplicate rows, atomic writes,
  validation, scheduling conflicts, deletion guards, room-status logic and PDF generation.
* `tools/flow_test.py` boots the real Kivy app in a temporary data directory and drives the actual
  forms: adding a teacher, rejecting a duplicate, rejecting a teacher clash, adding a valid class,
  exporting three PDF sets from the student dashboard, and adding a test as a teacher. It then reloads
  the CSVs from disk to prove persistence.
* `tools/smoke_ui.py` walks every dashboard and captures the framebuffer for visual review.

### Rebuilding the installer

```bat
build_installer.bat
```

This freezes the app with PyInstaller (onedir, windowed) and compiles `installer/installer.iss` with
Inno Setup 6, producing `installer_output/AUB_Class_Routine_Manager_Setup.exe`. Inno Setup is the only
extra tool: `winget install JRSoftware.InnoSetup --scope user`.

`pymupdf` is optional and only used by one PDF-text test (the test skips if it is missing).

---

## Design

The interface was built from a small token system rather than per-screen styling:

* **Surfaces** `#F1F5F9` background, white cards, `#E2E8F0` hairlines.
* **Text** navy `#0F172A`, body `#1E293B`, secondary `#475569`, captions `#66758A` — all ≥ 4.5:1 on
  white. Sidebar captions use `#94A3B8` on navy (≈ 7.2:1).
* **Accents** blue `#1D4ED8` (primary), emerald `#047857` (available/success), amber `#B45309`
  (warning/labs), crimson `#B91C1C` (destructive), with soft tints for badges.
* **Spacing** 4-based scale; 10/14 px radii; Segoe UI/DejaVu UI font registered over Kivy's default.
* **Interaction** every destructive action is behind a named confirmation dialog; forms show errors
  inline and at the top of the dialog; empty tables have a written empty state; toasts report the
  outcome of saves and exports with an **Open** action.
* **Accessibility** icons are vector shapes (no emoji), colour is never the only signal (state badges
  carry text), fields have visible labels plus a required marker, and the main grid fits a
  1180 × 760 window.

### Research references

The nine repositories were audited for licensing, stack, maintenance and transferable
UX/architecture ideas — full notes in [`docs/repo-research-audit.md`](docs/repo-research-audit.md).
The ideas that shaped this implementation:

* **hallmark** — "the page ends on its action", real empty states, tiered quality gates.
* **impeccable** — P0–P3 review discipline, named destructive confirmations, first-run/empty-state
  handling.
* **ui-ux-pro-max-skill** — token-based palettes and AA-checked text pairs.
* **ponytail** — reuse Kivy's built-in widgets before writing custom ones (the picker/form layer is a
  thin composition over `ModalView`, `ScrollView` and `TextInput`).
* **onyx / Scrapling / rea / humanizer / last30days** — reviewed and deliberately not adopted; they
  solve unrelated problems (RAG, scraping, reverse engineering, prose editing, social research).

> Caveat from the audit: the GitHub API star counts returned for several repos are implausibly high
> for their age, so they are recorded as reported rather than treated as verified. License, language
> and last-push data are reliable.

---

## Limitations and next steps

* **Authenticated, multi-department.** The app launches to a login screen; the first run (or a legacy
  install being migrated) opens an administrator setup wizard — no default credentials ship. Admins
  manage users, custom roles and departments from a dedicated dashboard; coordinators are scoped to
  their department. See `docs/AUTH_AND_ROLES.md`.
* **Fixed weekly grid.** Six slots per day are assumed; irregular class lengths would need a
  free-form scheduler with drag-and-drop.
* **No attendance, notifications or ICS export** (a natural next feature: `.ics` calendar files).
* **External edits while running.** If someone edits a CSV in Excel while the app is open, use
  *Reload CSV files*; last write wins.
* **Fonts.** Bengali/Arabic names require a shaped font in both Kivy and fpdf2 (HarfBuzz).
* The demo semester is dated Fall 2026; change the semester field on a course to match the real term.

---

## Project origin

This workspace contained no pre-existing application code when the build started, so the app was
implemented from scratch. The nine GitHub repositories were used strictly as
research references (READMEs, licenses, architecture/UX patterns); none of their code is included.
