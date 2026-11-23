# Security Model

Device-to-device, local network only. The model assumes a hostile local network and an honest but
occasionally careless user; it does not assume the desktop PC is uncompromised.

## 1. Assets

| Asset | Where it lives | Protection |
|---|---|---|
| Pairing token | phone Keystore-encrypted prefs; SHA-256 digest on the desktop | AES-GCM with a non-exportable Android Keystore key; never logged |
| Long-term desktop identity | `companion-cert.pem` + key in the desktop data directory | self-signed RSA-3072, key chmod 600 where supported |
| Clipboard content | memory only | never written to disk, never logged, never in error text |
| Notification content | memory only | same; optional redaction; per-app blocklist |
| Transferred files | app storage until saved | streamed, checksummed, partial files removed |
| Session traffic | TLS socket on the LAN | TLS 1.2+ with pinned certificate |

## 2. Threats and controls

| Threat | Control | Where |
|---|---|---|
| Passive LAN sniffing | TLS 1.2 minimum, TLS 1.3 negotiated | `CompanionServer.start`, `SecureSocket` |
| Connection to an impostor desktop | Certificate pinning on SHA-256 of DER; mismatch is a hard failure, never a prompt | `client.dart` `onBadCertificate` |
| Silent certificate substitution later | Pin is stored at pairing and compared on every connect | same |
| Unauthorised phone | Bearer token required in `hello`; unknown/revoked token is fatal | `Session._hello`, `TokenStore.verify` |
| Token theft from the desktop | Only SHA-256 digests are stored; plaintext exists on the phone | `security.py` |
| Token theft from the phone | Ciphertext tied to the Keystore; `allowBackup=false` prevents cloud/ADB backup extraction | `Vault.kt`, manifest |
| Brute-force pairing | 6-digit code, 180 s TTL, 5 attempts, single use, constant-time compare | `consume_pairing_code` |
| Replay of a pairing code | Code is cleared on success and after the attempt limit | same |
| Oversized payload memory abuse | 1 MiB frame cap, 512 KiB clipboard cap, 4 GiB file cap, 8 concurrent transfers | `protocol.py` / `protocol.dart` |
| Path traversal via filename | Base name only, control characters and `<>:"|?*` stripped, leading dots removed, 200-char cap, no peer path ever used | `safe_name`, `safeFileName` |
| Partial file presented as complete | Write to `<id>.part`, verify size and SHA-256, then atomic rename | `_file_done`, `_finishInbound` |
| Out-of-order or oversized chunks | Strict sequence and declared-size checks; violation aborts the transfer | `_on_chunk` |
| Malformed or unknown messages | Validated per type; unknown types answered with a non-fatal error; malformed frames close the session | `protocol.py`, `_on_message` |
| Injection into file contents | Bytes are streamed verbatim; no shell, no URL fetching of received content | file pipeline |
| Unsafe URL schemes | Only absolute http/https with a host; `javascript:`, `file:`, `intent:`, `data:` rejected on both ends | `validate_url`, `isValidUrl` |
| Accidental reply to the wrong chat | Reply is sent through the original notification's own `RemoteInput` action, keyed by the notification key; absent action returns `ok:false` | `NotificationRelay.sendReply` |

## 3. Pairing trust model — the honest caveat

Pairing is **trust-on-first-use with a one-time code**, not an out-of-band fingerprint comparison.
The phone accepts the certificate presented on the first connection and pins its SHA-256. If an
active attacker can intercept that first connection *and* the user types the intercepted code, the
attacker could be pinned instead.

What reduces the risk: the code is short-lived and single-use, it is visible only on the desktop
screen, and the desktop displays the certificate fingerprint that can be compared with the phone's
device screen afterwards. What would remove the risk: scanning a QR that carries the fingerprint, or
reading the fingerprint aloud before confirming.

This limitation is documented rather than hidden. There is no claim of "verified device identity"
beyond the pinned certificate.

## 4. What the desktop never trusts

- Any message before `hello`/`pair.request` is refused.
- Filenames, sizes and hashes are all validated before use.
- File bytes are never executed, opened, or forwarded to another service.
- Notification text is displayed only in the desktop-side callback; the CLI prints the package name,
  not the content.
- Clipboard text is applied to the Windows clipboard only; it is not evaluated.

## 5. Data retention

| Data | Retention |
|---|---|
| Settings and paired devices | until the user unpairs/uninstalls |
| Token ciphertext | until unpair |
| Clipboard history | memory, cleared when the process dies |
| Notification log | memory, last 50 |
| Received files | app storage until the user deletes them or uninstalls |
| Desktop device records | until revoked or the file is deleted |

No analytics, no crash reporter, no cloud storage, no account.

## 6. Residual risks

- A compromised desktop can read whatever the user sends it; this is inherent to the product.
- Rooted phones expose Keystore-protected data to a determined attacker.
- Local network attackers can observe that two hosts are exchanging TLS traffic (metadata), not the
  contents.
- There is no certificate rotation or revocation list; the desktop certificate is valid for ten
  years, and revoking a phone is done by removing its record (no desktop UI for this yet).
- Notification replies perform a real action in another app. The user initiates every reply; the
  app cannot reply on its own.

## 7. Non-goals

Internet-wide connectivity, NAT traversal, multi-user accounts, end-to-end encrypted cloud backup,
and defence against a malicious operating system on either device.
