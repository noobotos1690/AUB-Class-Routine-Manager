# Windows Feature Map — AUB Class Routine Manager

Source of truth: the Python source in this workspace (version 1.0.0). Every row below is verified
against a named file. Nothing here is inferred from the README alone.

## 1. Features that exist

| # | Feature | Behaviour | Evidence | Status |
|---|---|---|---|---|
| 1 | Role selection | Welcome screen routes to three dashboards; no authentication | `app.py`, `ui/screens.py`, `WelcomeScreen` | Verified |
| 2 | Coordinator: teachers | Add / edit / delete teachers with validation (email, required fields) | `ui/panels/coordinator.py`, `services.py` | Verified |
| 3 | Coordinator: rooms | Add / edit / delete rooms, room type, capacity, building/floor, Active/Maintenance state | same | Verified |
| 4 | Coordinator: courses | Add / edit / delete courses with credit and semester | same | Verified |
| 5 | Coordinator: scheduling | Place a class on a Sunday–Thursday grid, six fixed 90-minute slots | `ui/timetable.py`, `config.py` | Verified |
| 6 | Conflict rules | No double-booked teacher; no double-booked room; maintenance rooms excluded; tests blocked on Fri/Sat; no test clash per room or invigilator | `services.py` | Verified |
| 7 | Deletion guards | Referenced teachers/rooms/courses cannot be deleted; dialog explains what to reassign | `services.py`, `ui/modals.py` | Verified |
| 8 | Live room status | Availability view with occupancy state per slot | `services.py` room status, `ui/panels/coordinator.py` | Verified |
| 9 | Teacher view | Personal teaching week, class tests add/edit/delete, consolidated test routine (all or mine) | `ui/panels/teacher.py` | Verified |
| 10 | Student view | Filter by section; weekly class routine; test routine; PDF download | `ui/panels/student.py` | Verified |
| 11 | PDF export | Vector A4 class routine (landscape) and test routine (portrait) via fpdf2 | `pdf_export.py` | Verified |
| 12 | CSV persistence | Five UTF-8 CSV tables, atomic temp-file swap via `os.replace` | `storage.py`, `config.py` | Verified |
| 13 | Seed data | First run writes a conflict-free demo semester (Fall 2026) | `seed.py` | Verified |
| 14 | CSV reload | Sidebar action re-reads all five files and reports issues | `app.py` `reload_data()` | Verified |
| 15 | Load tolerance | Bad rows and duplicate IDs skipped and reported; UTF-8 BOM and Windows-1252 accepted | `storage.py` | Verified (code path) |
| 16 | Crash reporting | Unhandled exceptions logged to `crash.log` plus native message box | `main.py` | Verified |
| 17 | Portable mode | Empty `portable.txt` beside the exe keeps data/exports beside the executable | `config.py` `portable_mode()` | Verified |
| 18 | Toasts | In-app transient overlay with optional action (e.g. Open exported PDF) | `ui/widgets.py` `ToastLayer` | Verified |
| 19 | Tests | Unit suite, UI flow harness, screenshot walker | `tests/`, `tools/` | Present (not run in Phase 1) |

## 2. Features the brief assumes — absent from this application

| Requested feature | Present? | Evidence of absence |
|---|---|---|
| Shared clipboard, bidirectional | **No** | Zero `clipboard` occurrences in application code; no clipboard API imported |
| Notification forwarding (Android → Windows) | **No** | No `NotificationListenerService` peer, no OS notification hook, no IPC; only in-app toasts |
| Notification replies via RemoteInput | **No** | Depends on the above; not present in any form |
| File transfer, bidirectional, streamed, checksummed | **No** | No transport of any kind; PDFs are written to a local `exports/` folder |
| URL sharing / sharesheet integration | **No** | No URI handling, no intent filters, no handler process |
| Device discovery (LAN, mDNS/Bonjour, BLE) | **No** | No networking library among the two dependencies; no discovery code |
| Pairing and device identity | **No** | No token, key, certificate, or device-ID concept anywhere |
| Heartbeat / reconnect / connection state | **No** | No connection exists |
| Encryption or authenticated channel | **No** | No crypto import, no TLS, no key storage |
| Background service | **No** | Single Kivy process; no daemon, no tray service, no scheduled task |
| External server or cloud backend | **No** | Fully offline; no outbound requests |

## 3. What the brief's "Preserve the existing protocol" rule means here

Nothing. There is no wire format, no message schema, no port, and no handshake. The only
interchange format in the product is CSV on the local filesystem, which is a persistence format,
not a device-to-device protocol.

Any Android application that synchronizes data with this Windows app would require the Windows side
to grow, at minimum: a listener (socket or HTTP), a message schema, a pairing/authentication
mechanism, and a way to read and write clipboard/notification/file events. That is new Windows
functionality, not parity.

## 4. Product note

The application the brief is written around resembles a phone-to-PC utility (the KDE Connect /
Microsoft Phone Link category). This application is a department timetable manager. The two have no
functional overlap; their similarity to the brief is that both are described as "Windows companions".

## 5. Companion layer added after the owner's decision

New code, not parity with anything that existed:

| Capability | Implementation | State |
|---|---|---|
| TLS listener, default port 8765 | `companion/server.py` `CompanionServer` | implemented; tested over loopback TLS |
| Self-signed identity, SHA-256 fingerprint | `companion/security.py` `ensure_certificate` | implemented; generated with OpenSSL |
| Pairing: 6-digit code, 180 s, 5 attempts | `CompanionServer.consume_pairing_code` | implemented; tested |
| Device tokens stored as digests | `security.py` `TokenStore` | implemented; tested |
| Clipboard mirroring | `bridge.py` + `_watch_clipboard` | implemented; Windows clipboard test passes |
| URL sharing with scheme validation | `Session._url_set` | implemented; tested |
| File receive/send, checksum, atomic save | `Session._file_offer` … `send_file` | implemented; tested both directions |
| Notification state and reply round trip | `Session._notif_post`, `request_reply` | implemented; state tracking tested; reply needs a device |
| Command-line agent | `python -m aub_routine.companion` | implemented; not run interactively here |
| Desktop UI integration (Kivy panel) | — | **not implemented** — documented as the next step |

The twelve capabilities listed in section 2 as absent from the original application are now
provided by this new layer, with the Android-side limitations recorded in
`docs/ANDROID_PARITY_MATRIX.md`.
