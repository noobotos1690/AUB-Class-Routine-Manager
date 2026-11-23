# Reverse Engineering Report — AUB Class Routine Manager

Status: Phase 1 complete for the code that exists in this workspace. Phase 2 (Android parity) is
blocked on target identity — see the last section.

## 1. Method and REA applicability

The REA skill instructions were read in full before investigation. REA's own routing rule applies
here: *"For ordinary analysis of a complete source repository, use normal repository tools and do not
run REA readiness or provider commands"*, and *"Skip REA for ordinary source-repository architecture
analysis."*

Both conditions hold. The complete Python source is present and is the authoritative implementation;
no claim in this report depends on a shipped binary, decompilation, or behavior that source cannot
establish. No REA MCP tools are registered in this environment either (installing the skill supplies
instructions only), so no `rea` server was called and none was needed.

The shipped artifacts (`dist/`, `installer_output/`) were inventoried but not analyzed, because there
is no open question about them that source does not already answer.

## 2. Target identity (verified)

| Fact | Value | Evidence |
|---|---|---|
| Product name | AUB Class Routine Manager | `config.py` `APP_NAME` |
| Version | 1.0.0 | `config.py` `APP_VERSION` |
| Domain | Department of CSE, Asian University of Bangladesh | `config.py` `UNIVERSITY`, `DEPARTMENT` |
| Language / UI toolkit | Python 3 (`from __future__ import annotations` throughout), Kivy | `main.py`, `aub_routine/` |
| Dependencies | `kivy[base]==2.3.1`, `fpdf2>=2.9.0,<3.0.0` — exactly two | `requirements.txt` |
| Packaging | PyInstaller onedir (`dist/AUB Class Routine Manager/` with `_internal/`) + Inno Setup script | `tools/build_installer.ps1`, `installer/installer.iss` |
| Shipped installer | `installer_output/AUB_Class_Routine_Manager_Setup.exe` | directory listing |
| Persistence | Five UTF-8 CSV files | `config.py` `CSV_FILES`, `storage.py` |
| Desktop only | Kivy window, 1400×880 default, 1180×740 minimum | `main.py` `configure_kivy()` |

## 3. Architecture (verified)

**Entry point.** `main.py` → `install_exception_hook()` (writes `crash.log` into the data directory,
then shows a native `MessageBoxW`) → `configure_kivy()` → `AUBRoutineApp().run()`.

**Composition root.** `aub_routine/app.py` `AUBRoutineApp.build()` constructs, in order:
`theme.register_fonts()` → `DataStore()` → `store.load()` (returns a list of load issues) →
`RoutineService(store)` → a `ScreenManager` with `SlideTransition` holding `WelcomeScreen`,
`CoordinatorScreen`, `TeacherScreen`, `StudentScreen` → `ToastLayer` overlay. A `Clock.schedule_once`
fires `_after_start` 0.5 s after build to announce seeding or load issues.

**Navigation.** `show_dashboard(role)` maps `"coordinator" | "teacher" | "student"` to a screen,
calls `screen.rebuild()`, then switches. `show_welcome()` returns to the role chooser. There is no
URL router and no deep linking.

**Layering.** `config` (constants, path resolution) → `models` (dataclasses) → `storage` (CSV
read/write, atomic swap, seeding) → `services` (validation, conflict rules, CRUD, room status) →
`ui/` (theme, icons, widgets, modals, timetable grid, screens, panels). `pdf_export` sits beside
`services` and depends on `fpdf2`.

**UI surface.** `ui/theme.py`, `ui/icons.py` (vector icons drawn on the Kivy canvas), `ui/widgets.py`
(cards, buttons, fields, tables, toast layer), `ui/modals.py` (picker/form/confirm dialogs),
`ui/timetable.py` (shared weekly grid), `ui/screens.py` (welcome + three dashboard shells),
`ui/panels/{base,coordinator,teacher,student}.py`.

**Persistence semantics.** Writes go to a temporary file and are swapped in with `os.replace`, so a
crash cannot leave a partially written CSV (`storage.py`, documented in the README). Malformed rows
and duplicate IDs are skipped and reported rather than aborting the load. A sidebar action re-reads
the files (`reload_data()` in `app.py`). `on_stop()` saves all tables.

**Path resolution.** `data_dir()` priority: `AUB_DATA_DIR` → portable (`portable.txt` beside the exe)
→ frozen per-user `%LOCALAPPDATA%` → source checkout `data/`. `export_dir()` mirrors this with
`AUB_EXPORT_DIR`.

**Domain rules.** Sunday–Thursday week, six 90-minute slots, sections A/B/C, room types
Classroom/Lab, room states Active/Maintenance, test types Class Test/Quiz/Midterm, five designations
(`config.py`). Conflict and deletion-guard logic lives in `services.py`.

**PDF output.** `pdf_export.py` builds two fpdf2 documents — an A4 landscape class routine and an A4
portrait test routine with repeatable headers — with Unicode font fallback (Segoe UI / DejaVu Sans →
Helvetica).

## 4. Communication architecture — the decisive finding

**There is none.** Verified by exhaustive search, not by assumption:

- Zero imports of `socket`, `ssl`, `http`, `urllib`, `requests`, `asyncio`, `ftplib`, `smtplib`,
  `websockets`, `aiohttp`, or `zeroconf` anywhere in the Python source.
- Zero occurrences of `clipboard` in application code.
- Zero occurrences of pairing, discovery, mDNS/Bonjour, heartbeat, token, or port configuration.
- Dependency list contains no networking library at all — only Kivy and fpdf2.
- The only `notification` hits are the in-app `ToastLayer` docstring and two test assertions about
  toast messages; these are transient UI overlays inside the Kivy window, not OS notifications.
- The only `android`/`phone` hits are (a) student phone numbers in the `teachers` table and (b)
  Kivy's own bundled `screen.py` device-dimension table inside `dist/`, which is third-party runtime
  data, not application code.

Consequently there is no transport, no framing, no serialization format beyond CSV, no encryption, no
device identity, no pairing flow, no heartbeat, and no reconnection logic to reverse engineer or
preserve. This application does not talk to a phone, a server, or any other process.

## 5. Artifacts

| Artifact | State |
|---|---|
| `dist/AUB Class Routine Manager/` | PyInstaller onedir build tree (contains `_internal/` with Kivy, fpdf2, docutils) |
| `installer_output/AUB_Class_Routine_Manager_Setup.exe` | Compiled Inno Setup installer |
| `installer/installer.iss` | Shortcuts, uninstall entry, per-user install definition |
| `tests/test_core.py` | Unit suite (claimed 36 tests in README; not executed in this pass) |
| `tools/flow_test.py`, `tools/smoke_ui.py` | UI flow harness and screenshot walker |

## 6. Unknowns and limitations

- **Runtime not observed.** All findings are static. The GUI was not launched in this pass, so
  behavior such as font registration and toast timing is inferred from source, not watched.
- **Binary not compared to source.** The PyInstaller tree is consistent with the source layout by
  file inventory only; no byte-level equivalence was established.
- **README claims unverified.** "28 MB", "36 unit tests", "20 end-to-end UI checks", "38 unit tests"
  style figures and the contrast ratios were not re-measured here.
- **REA runtime tools unavailable.** No MCP registration exists, so no live instrumentation, trace,
  or capture was performed. Nothing in the report depends on it.
- **Workspace scope.** `O:\Documents\Freebuff Project` contains exactly one directory, this project.
  No sibling Windows companion application is present, and no other repository was inspected.

## 7. Conclusion and blocker

The application in this workspace is a single-user, offline, file-backed timetable manager for one
department. The companion application described in the brief — bidirectional clipboard sync,
notification forwarding with RemoteInput replies, bidirectional file transfer, and URL sharing over a
discovered and paired secure channel — **has no counterpart in this codebase**. None of the four
features exists in any form, and there is no protocol whose compatibility could be preserved.

Phase 2 therefore cannot produce a parity matrix for real features. Building the requested Android
application now would require inventing both the Windows-side features and the protocol that carries
them, which the brief explicitly forbids ("Never invent undocumented APIs or communication
protocols").

That requires a decision from the owner of the product, not another inspection pass:
point this work at the actual Windows companion application, or authorize building the sync layer
from scratch on both ends as a new, documented interoperability contract.

## 8. Update — decision taken and companion delivered

The owner authorized the second path: build a new, documented interoperability contract. No claim of
compatibility with a pre-existing protocol is made anywhere, and the Phase 1 findings above stand
unchanged.

Delivered since that decision:

- `docs/NETWORK_PROTOCOL.md` — version 1 contract (TLS, pinning, framing, pairing, clipboard, URLs,
  files, notifications, replies, limits).
- `aub_routine/companion/` — desktop agent in standard-library Python: TLS listener, certificate
  generation, hashed token store, pairing rules, clipboard watcher, file transfer with checksum and
  atomic rename, notification state, reply round trip, CLI entry point.
- `companion_app/` — Flutter application with a Kotlin layer for the notification listener,
  RemoteInput replies, share intake, SAF files, clipboard and Keystore-backed token storage.
- Tests: 26 Python cases, 10 Dart cases, and a cross-language probe (`tools/interop_check.py`).

One defect was found by that probe and fixed: the desktop's `file.offer` handler discarded the
sender's `transfer_id` and minted its own, so the client's accept waiter could never match. The
Python unit test had trusted whatever id came back and therefore missed it; the test now asserts
that the receiver echoes the offered id, which is what the contract requires.

Evidence boundary: the protocol and both codecs are executed in tests, and Dart↔Python interop is
verified over a real TLS socket. Android framework paths (listener, RemoteInput, SAF, Keystore,
clipboard) compile into the APK but were not exercised on a device, because none was connected.
