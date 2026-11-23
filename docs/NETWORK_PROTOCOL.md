# Network Protocol — AUB Companion

Status: **new contract**, version 1. No pre-existing protocol existed to preserve; this document is
the authoritative specification, and `aub_routine/companion/protocol.py` is its executable form.

## 1. Why there is no legacy protocol

The Windows application (`AUB Class Routine Manager` 1.0.0) is an offline, CSV-backed Kivy desktop
app with no networking code, no device identity and no transport. Verified in
`docs/REVERSE_ENGINEERING_REPORT.md`. Any device-to-device feature is therefore new on both ends,
and this contract is the one place its behaviour is defined. Implementations must not diverge from
it silently; changes require a version bump and a note in this file.

## 2. Transport

- **TCP, TLS 1.2+ (TLS 1.3 negotiated where available)**, server on the desktop, client on Android.
- Default port **8765**. Port is user-visible in the app and in the pairing payload.
- One connection per phone. The desktop accepts several phones concurrently; a phone may hold one
  session at a time.
- The desktop presents a self-signed certificate generated once and stored under
  `<data>/companion/companion-cert.pem` (+ private key, restricted to the user account).
- **Identity is the certificate.** The phone pins the SHA-256 fingerprint of the DER certificate it
  accepted during pairing. A different certificate on a later connection is a hard failure, not a
  prompt. The desktop never rotates the certificate implicitly.
- The phone authenticates with a bearer token issued at pairing, sent in `hello`. Tokens are stored
  as SHA-256 digests on the desktop; the plaintext exists only on the phone (Android Keystore).
- No cleartext fallback. If TLS cannot be established, the app reports the failure and stops.

## 3. Framing

Every frame is:

```
4 bytes  body length, unsigned big-endian
1 byte   kind: 1 = JSON, 2 = binary chunk
N bytes  body
```

- Maximum body size: **1 MiB**. A larger declared length is a protocol violation and the connection
  is closed.
- JSON bodies are UTF-8 objects (`{}`), serialized compactly, `ensure_ascii=false`.
- Binary bodies are file chunks: `16-byte transfer id | 4-byte big-endian sequence | payload`
  (max 64 KiB payload).

## 4. Message shape

Control messages are JSON objects with a `type` string. Request/response messages may carry an
opaque `id` (string) which the responder echoes in `ack` or `error`.

```
{ "type": "clip.set", "id": "17", "text": "…" }
{ "type": "ack", "id": "17", "ok": true }
{ "type": "error", "code": "bad_message", "message": "…", "fatal": false }
```

Unknown `type` values get a non-fatal `error`. Malformed frames close the connection.

## 5. Handshake

### 5.1 Pairing (once per phone)

Desktop generates a 6-digit code, valid **180 s**, **5 attempts**, single use.

```
phone → desktop  { "type": "pair.request", "code": "418702",
                   "device_name": "Pixel 8", "platform": "android" }

desktop → phone  { "type": "pair.ok", "protocol": 1,
                   "client_id": "6b0f…", "token": "<43-char base64url>",
                   "desktop": { "name": "DESKTOP-7", "fingerprint": "<sha256 hex>",
                                "platform": "windows" } }

desktop → phone  { "type": "pair.rejected", "reason": "wrong code" }
```

The desktop displays the code, its own certificate fingerprint, and a QR payload:

```
aubcomp://pair?host=192.168.0.14&port=8765&fp=<sha256 hex>&code=418702
```

The QR is a convenience only; the code and fingerprint must be independently visible so a user can
verify them.

### 5.2 Session

```
phone → desktop  { "type": "hello", "token": "<token>", "protocol": 1 }

desktop → phone  { "type": "hello.ok", "protocol": 1,
                   "desktop": { … }, "capabilities": ["clipboard","url","file","notification"] }
```

A bad token produces `error` with `code: "bad_token"`, `fatal: true`, and the connection closes.
Before `hello` (or `pair.request`), every other message is refused with `code: "unauthenticated"`.

## 6. Clipboard

```
either → other  { "type": "clip.set", "text": "…", "hash": "<sha256 hex>", "origin": "android"|"desktop" }
other  → either { "type": "ack", "id": "…", "ok": true }
```

- Limit: **512 KiB of UTF-8** (checked before sending and on receipt).
- `hash` is SHA-256 of the UTF-8 text; it exists solely for loop suppression.
- **Loop prevention:** a receiver records the hash it just applied and does not echo that exact text
  back. The desktop additionally suppresses hashes it wrote to its own clipboard.
- Text is transmitted exactly (LF preserved, no newline normalisation); the app must not rewrite it.
- Clipboard content is never logged, never persisted to disk, and never included in error messages.

## 7. URLs

```
either → other  { "type": "url.set", "url": "https://…", "title": "optional" }
```

Only absolute `http` and `https` URLs with a host are accepted; anything else (including
`javascript:`, `file:`, `intent:`, `data:`) is rejected with `code: "invalid_url"`. Maximum 2048
characters. On receipt the desktop places the URL on the clipboard and records it as the last
shared URL.

## 8. Files

Bidirectional, streamed, resumable only by restart (v1).

### 8.1 Sender → receiver

```
sender    → receiver { "type": "file.offer", "transfer_id": "<32 hex>", "name": "notes.pdf",
                       "size": 204800, "sha256": "<hex>" }
receiver  → sender   { "type": "file.accept", "transfer_id": "<32 hex>" }
sender    → receiver binary frames, sequence 0,1,2…  (≤64 KiB payload each)
sender    → receiver { "type": "file.done", "transfer_id": "<32 hex>" }
receiver  → sender   { "type": "file.saved", "transfer_id": "…", "name": "notes.pdf" }
                     | { "type": "file.failed", "transfer_id": "…", "reason": "checksum mismatch" }
```

- Size limit **4 GiB**. Concurrent inbound transfers per session: **8**.
- The receiver writes to `<incoming>/<transfer id>.part`, verifies the declared size and SHA-256 on
  `file.done`, and only then renames into place. A partial file must never be presented as complete.
- Filenames are reduced to their base name (no path separators, no `..`), truncated to 200
  characters; collisions become `name (2).ext`.
- Cancellation: `{ "type": "file.abort", "transfer_id": "…" }` from either side; the receiver
  deletes its partial file.
- Out-of-order or oversized chunks abort the transfer.

### 8.2 Interruption

A dropped connection leaves an orphaned `.part` file. It is deleted when the session closes. No
silent resumption is attempted in v1; the UI offers a retry.

## 9. Notifications

### 9.1 Android → desktop

```
phone → desktop { "type": "notif.post", "id": "…", "key": "0|com.app|42|null|10123",
                  "app": "Messages", "package": "com.google.android.apps.messaging",
                  "title": "Ada", "text": "See you at 5", "posted_at": 1762900000.0,
                  "has_reply": true }
phone → desktop { "type": "notif.remove", "key": "…" }
```

`key` is the Android `StatusBarNotification` key; updates replace the record with the same key. The
desktop keeps the latest state per key in memory for the session lifetime and never writes it to
disk. `text` is truncated to 2000 characters, `title` to 500.

### 9.2 Reply initiated from the desktop

```
desktop → phone { "type": "notif.reply.request", "id": "r1", "key": "…", "text": "On my way" }
phone → desktop { "type": "notif.reply.result", "id": "r1", "ok": true }
                { "type": "notif.reply.result", "id": "r1", "ok": false, "reason": "no reply action" }
```

The phone sends the reply through the original notification's `RemoteInput` action, so it appears in
the originating app exactly as if typed on the phone. If the notification exposes no reply action,
`ok: false` is returned; the desktop must show that failure rather than pretending success.

## 10. Keepalive, timeouts, reconnection

- `ping` → `pong`, sent by the phone every **20 s**; the desktop replies.
- Idle timeout: **90 s** without any frame closes the session on both ends.
- Reconnection: the phone retries with exponential backoff (1, 2, 4, 8, 16, 30 s, then 30 s
  steady) while the app is in the foreground or a user-initiated transfer is running. It does not
  hold a socket open indefinitely in the background.
- On reconnect the phone re-sends `hello` and refreshes state; nothing is queued across a
  disconnection except an explicit user retry.

## 11. Errors and limits summary

| Code | Meaning | Fatal |
|---|---|---|
| `bad_frame` | frame length/encoding violation | yes |
| `bad_message` | message failed validation | no |
| `unauthenticated` | message before `hello` | no |
| `bad_token` | unknown or revoked token | yes |
| `invalid_url` | scheme/host rejected | no |
| `too_large` | clipboard or file over limit | no |
| `unknown_transfer` | chunk for an unknown id | no |
| `unknown_type` | unsupported `type` | no |

## 12. What this protocol does not do

No cloud relay, no account system, no telemetry, no remote access outside the local network, no
notification history retention, no background clipboard monitoring on Android (the platform forbids
it), and no claim that every notification supports replies.
