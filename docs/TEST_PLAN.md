# Test Plan and Results

Everything below was run on 12 November 2026 on the development machine (Windows 10 22H2,
Python 3.12.2 venv, Flutter 3.47.5, JDK 17). No Android device or emulator was connected, so no
Android-specific path is claimed as device-tested.

## 1. Automated suites

### Desktop core — `tests/test_core.py` + `tests/test_auth.py` (unittest)

CSV storage and atomic writes, validation and conflict rules (teacher/room clashes, Saturday
off-day, section A/B only), department foreign keys and coordinator scoping, PDF exports, PBKDF2
hashing and policy, login throttle, `must_change_password`, permission denial for non-admin
actors, last-admin guards, and user serialization without hashes.

### Desktop agent — `tests/test_companion.py` (unittest)

| Group | Cases |
|---|---|
| Framing | JSON round-trip with Unicode/newlines, oversized frame rejection, binary chunk layout, 16-byte id enforcement, short body rejection, clipboard limit |
| URL validation | http/https accepted; `javascript:`, `file:`, `intent:`, `data:`, bare host, relative path rejected |
| Tokens | issue/verify/revoke; plaintext never written to disk |
| Clipboard loop | a recorded digest is not rebroadcast |
| Session over TLS | pair then hello; unauthenticated refusal; wrong code leaves pairing open; attempt limiting; revoked token fatal; clipboard ack; invalid URL non-fatal; file transfer with checksum and save; checksum mismatch; abort cleanup; path traversal; duplicate name suffix; unknown type; notification state tracking |
| Windows clipboard | Unicode/multiline round-trip with restoration |

**Result: 26 tests, all passing.**

### Android client — `companion_app/test/widget_test.dart` (flutter_test)

Frame round-trip and split delivery, oversize rejection, chunk layout, short id rejection, URL
scheme rules, filename sanitisation, SHA-256 vector, settings JSON round-trip, active-device
fallback. **Result: 10 tests, all passing.**

### Cross-language integration — `tools/interop_check.py`

Starts the real Python agent on a loopback TLS port, runs `companion_app/tool/probe.dart` with the
Dart client, and asserts the desktop actually received everything:

| Step | Assertion | Result |
|---|---|---|
| Pairing with a one-time code | `pair.ok`, token stored (1 device) | pass |
| Clipboard text | acknowledged, written to the Windows clipboard | pass |
| URL | acknowledged and recorded as the last shared URL | pass |
| File offer + 64 KiB chunks + done | saved under the incoming directory with matching content | pass |
| Cleanup | no `.part` file remains | pass |

**Result: PASS.** This harness is what caught the transfer-id echo bug described in
`docs/REVERSE_ENGINEERING_REPORT.md` §8.

### Static analysis

- `flutter analyze`: **No issues found.**
- `flutter build apk --release`: **succeeded**, 50,544,806 bytes.

## 2. Covered by unit tests, not by device tests

These paths are implemented and unit-testable in isolation, but require Android to execute fully:

- Notification listener callback and RemoteInput reply
- Share-sheet intake (`ACTION_SEND`)
- SAF pick/save
- Keystore token storage
- Clipboard read/write through `ClipboardManager`
- Adaptive layout at tablet widths

## 3. Manual test matrix (requires hardware — not run)

| ID | Scenario | Expected |
|---|---|---|
| M1 | Install APK on Android 13+ phone | launches to onboarding |
| M2 | Pair with the desktop code | dashboard shows Connected |
| M3 | Copy on PC, open app | phone clipboard holds the text |
| M4 | Press "Use phone clipboard" | PC clipboard updated, ack shown |
| M5 | Share a URL from Chrome | PC records the URL |
| M6 | Grant notification access, send a chat message | Alerts list and desktop log show it |
| M7 | Reply from the desktop to a chat notification | message appears in the chat app; failure reported otherwise |
| M8 | Send a 500 MB file from the phone | progress advances; checksum passes; no memory spike |
| M9 | Receive a file, tap "Save to Downloads" | file appears in Downloads with the right bytes |
| M10 | Drop Wi-Fi mid-transfer | transfer marked failed; `.part` removed |
| M11 | Rotate to landscape / 200% text | content scrolls, nothing clipped |
| M12 | Reboot both devices, reopen app | reconnects automatically with stored token |
| M13 | Revoke notification access while running | forwarding stops after refresh |

## 4. Reconnection, restart and interruption

Implemented: 20 s heartbeat, 90 s idle timeout, six-step backoff (1–30 s), pending requests failed
cleanly on disconnect, partial files deleted on session close, settings and tokens reloaded at
launch. Exercised in the Python session tests for disconnect/cleanup; not exercised end-to-end
across a real network drop.

## 5. Reproducing

```bash
# desktop
.venv/Scripts/python.exe -m unittest discover -s tests -p "test_companion.py" -v
.venv/Scripts/python.exe tools/interop_check.py

# android
cd companion_app
flutter analyze
flutter test
flutter build apk --release
```

## 6. Honest summary

- Verified by execution: the wire protocol, both codecs, the TLS handshake and pinning logic, pairing
  rules, checksum-verified file transfer, filename safety, URL policy, settings model, and the
  cross-language client/server pairing.
- Not verified: every Android UI screen visually, every permission flow on a real device, and any
  manufacturer-specific background behaviour. The APK compiles and installs as a signed release
  build; that is not the same as having been used.
