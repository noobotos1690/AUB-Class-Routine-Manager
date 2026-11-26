# Android Parity Matrix

Updated after the greenfield decision: the Windows app had no device communication, so this matrix
compares the delivered Android app against the **new** companion contract
(`docs/NETWORK_PROTOCOL.md`) and the desktop agent that implements it.

Classification: Fully supported · Partially supported · Requires user interaction · Restricted by
Android · Not implemented · Requires Windows-side changes.

> **Routine app note (1.1.0):** `routine_app/` mirrors the desktop data model — a `departments`
table, `department_id` foreign keys on teachers/courses, sections A/B only and Friday as a
regular teaching/test day (Saturday remains the off day). Authentication ships in the desktop
app only this iteration; the Flutter routine app remains unauthenticated by design.

## 1. Connection and pairing

| Capability | Android | Desktop | Classification |
|---|---|---|---|
| Pair with a one-time code | 6-digit entry, address + port | code, TTL, attempt limit, hashed token | **Fully supported** |
| Encrypted transport | TLS client with pinning | TLS 1.2+ server, self-signed cert | **Fully supported** |
| Device identity | pinned SHA-256 fingerprint | certificate + device record | **Fully supported** (TOFU caveat in the security model) |
| Device management | list, connect, forget | token store, revoke API | **Partially supported** — no desktop UI to revoke |
| Automatic discovery | manual address entry | no advertisement | **Not implemented** — mDNS/Bonjour not added |
| Reconnection | backoff while app is open | session cleanup, idle timeout | **Partially supported** — no background service |
| QR pairing | not implemented | URI is printed | **Not implemented** — needs a camera dependency |

## 2. Clipboard

| Capability | Android | Desktop | Classification |
|---|---|---|---|
| PC → phone | applied automatically while connected | watcher polls the Windows clipboard | **Partially supported** — only while the app process is alive |
| Phone → PC | explicit button, share sheet, or typed text | ack after writing the clipboard | **Requires user interaction** |
| Background clipboard capture on Android | not attempted | — | **Restricted by Android** (API 29+) |
| Loop prevention | hash recorded on receipt | hash recorded on receipt and on write | **Fully supported** |
| Unicode and multiline | preserved byte-for-byte | preserved | **Fully supported** |
| Large text | 512 KiB cap enforced both ends | same | **Fully supported** |
| Enable/disable | Clipboard switch and Settings | `--no-clipboard` | **Fully supported** |

## 3. Notifications

| Capability | Android | Desktop | Classification |
|---|---|---|---|
| Forward posted notifications | `NotificationListenerService` → event channel → JSON | stored in memory for the session | **Partially supported** — needs access grant and a live app process |
| App name, title, body, package, time | extracted | received | **Fully supported** |
| Dismissal phone → PC | `onNotificationRemoved` | removes the record | **Fully supported** |
| Dismissal PC → phone | — | not sent | **Not implemented** — Android exposes no public dismiss API |
| Reply where RemoteInput exists | sent through the original action | request/result round trip | **Partially supported** — only notifications that expose a reply action |
| Reply everywhere | — | — | **Restricted by Android** — no universal reply mechanism |
| Per-app filtering | blocklist with UI | — | **Fully supported** |
| Sensitive content control | redaction switch strips title/body before send | receives empty content | **Fully supported** |
| Notification history | last 50, memory only | none persisted | **Fully supported** |

## 4. Files

| Capability | Android | Desktop | Classification |
|---|---|---|---|
| Phone → PC | SAF pick, cache copy, 64 KiB chunks | `.part` → checksum → rename | **Fully supported** |
| PC → phone | streamed into app storage | `send_file` API | **Fully supported** (desktop trigger is API/CLI only) |
| Streaming for large files | 4 GiB cap, chunked both ways | same | **Fully supported** |
| Progress | per-chunk progress bar | status callbacks | **Fully supported** |
| Cancellation | outgoing `file.abort` + UI button | aborts and deletes partial | **Partially supported** — no cancel control for incoming transfers |
| Integrity | SHA-256 both directions | SHA-256 | **Fully supported** |
| Partial-file protection | `.part` + atomic rename | `.part` + atomic rename | **Fully supported** |
| Duplicate names | `name (2).ext` | `name (2).ext` | **Fully supported** |
| Saving received files | SAF `ACTION_CREATE_DOCUMENT` | — | **Fully supported** |
| Storage permissions | none; per-document access | — | **Fully supported** |
| Retry | re-send from the retained cache copy | — | **Partially supported** — only while the cached copy exists |

## 5. URLs and sharing

| Capability | Android | Desktop | Classification |
|---|---|---|---|
| Phone → PC | share target, manual field | validated, written to clipboard | **Fully supported** |
| PC → phone | clipboard write + in-app list | `url.set` | **Fully supported** |
| Native Sharesheet target | `ACTION_SEND` text/plain and `*/*` | — | **Fully supported** |
| Validation | http/https, host required, 2048 cap | same rules | **Fully supported** |
| Copy/open actions | copy to clipboard; open via the OS | — | **Fully supported** |

## 6. Behaviour under interruption

| Capability | Status |
|---|---|
| Heartbeat and idle timeout | **Fully supported** — 20 s ping, 90 s timeout |
| Reconnect with backoff | **Partially supported** — while the app is running |
| Pending requests fail cleanly | **Fully supported** |
| Partial files removed | **Fully supported** on both ends |
| State restored after restart | **Fully supported** — settings and tokens persist; clipboard and notification logs intentionally do not |
| Uninterrupted background connectivity | **Restricted by Android** — not attempted; the app says so |

## 7. Windows-side work this required

The entire companion layer is new: TLS listener, certificate and pinning, pairing, token store,
clipboard watcher, file transfer, notification relay state, reply round trip, and a CLI. The
timetable features of the Windows app are untouched. No existing protocol was modified because none
existed.

## 8. What parity means here

Every feature in the brief now exists on both sides **except** the ones Android or honesty rules
out: background clipboard monitoring, universal notification replies, desktop-initiated dismissal,
automatic discovery, and QR pairing. Those are marked as restricted or unimplemented above rather
than approximated.
