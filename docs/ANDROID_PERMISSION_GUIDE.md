# Android Permission Guide

The app asks for one special access and no dangerous storage permissions. Everything below is
enforced by Android; the app never works around it.

## 1. Permissions actually declared

| Permission | Type | Why |
|---|---|---|
| `INTERNET` | normal | the TLS socket to the desktop |

That is the complete manifest permission list. Specifically:

- **No** `READ_EXTERNAL_STORAGE` / `WRITE_EXTERNAL_STORAGE` / `MANAGE_EXTERNAL_STORAGE`. Files are
  chosen and saved through the Storage Access Framework, which grants per-document access.
- **No** `POST_NOTIFICATIONS`. The app forwards notifications; it does not post its own, so the
  runtime notification permission would be unused.
- **No** `FOREGROUND_SERVICE` of any type. There is no always-on service to justify one.
- **No** Accessibility service. Clipboard and notification behaviour uses only public APIs.

## 2. Notification access (the one special grant)

Reading notifications requires the user to enable a `NotificationListenerService` in system
settings. Android provides no in-app permission dialog for this.

Steps on a stock Android build:

1. Settings → Notifications → **Device & app notifications** (wording varies by OEM).
2. Find **AUB Companion** in the list.
3. Enable **Allow notification access**, confirm the system warning.

The app opens this screen from onboarding, the Alerts screen and Settings. The app also offers
"Check again", because Android does not notify apps when the grant changes.

Consequences of not granting it: notification forwarding and replies stay off. Clipboard, files and
URLs continue to work. The rest of the app never blocks on this grant.

Revoking: the same screen, or Settings → Apps → AUB Companion → Notifications. Revocation can happen
while the app is running; forwarding then stops and the UI shows access as not granted after the
next refresh.

## 3. Clipboard

No permission exists for clipboard monitoring, and since **Android 10 (API 29)** only the focused
app (or the default input method) may read clipboard content.

What the app therefore does:

- Writes clipboard text received from the desktop (allowed at any time).
- Reads the clipboard **only** when the user presses "Use phone clipboard" on the Clipboard screen,
  while the app is in the foreground.
- Accepts text through the system share sheet, which the user initiates.

What it cannot do: mirror phone clipboard copies automatically. No Accessibility-service trick is
used, and none will be added.

## 4. Files (Storage Access Framework)

- **Send:** `ACTION_OPEN_DOCUMENT` with `*/*` and multiple selection. The document is copied into
  the app cache, streamed to the desktop, and the cache copy is deleted after a successful transfer.
- **Receive:** files land in the app's private files directory (`.../incoming`) and are offered to
  the user with "Save to Downloads", which opens `ACTION_CREATE_DOCUMENT`.

No broad storage permission is requested, and the app cannot read arbitrary phone storage.

## 5. Notifications the app itself posts

None. There is consequently no Android 13 notification permission prompt, and no channel setup.
Transfer progress is visible inside the app.

## 6. Background execution

The app keeps its socket while the app process is alive and in use. It does not run a foreground
service, does not request battery-optimisation exemption, and does not register for background
work.

What this means in practice:

- Incoming clipboard items and files arrive while the app is open. If the desktop sends while the
  app is closed, that traffic has no receiver and the transfer fails on the desktop side (the phone
  is not connected).
- Reconnection happens when the app is reopened, or automatically after a drop while it is open.
- Some manufacturers kill backgrounded apps aggressively. Because there is no background service,
  that affects only how quickly the app reconnects, not correctness.

Android 14+ foreground-service type rules and Android 15 time limits are therefore not engaged:
the app declares no service that would need a type.

## 7. Network and local discovery

The phone and PC must be on the same network. The app does not request location permission, because
it performs no Wi-Fi scanning and no mDNS; the desktop address is typed once during pairing.

Windows Firewall may block the desktop port (default 8765) on a "Public" network profile. That is a
desktop-side rule: allow the Python process or open the port for the private profile.

## 8. Troubleshooting permissions

| Symptom | Cause | Fix |
|---|---|---|
| "Access required" stays after granting | Android does not push grant changes | press "Refresh" |
| Clipboard button sends nothing | clipboard empty, or the app lost focus | focus the app, copy again, retry |
| Files cannot be picked | no document provider on the device | install a file manager, retry |
| Notifications never arrive on the PC | listener revoked, forwarding off, or package blocked | check Alerts screen and blocklist |
| Connection refused | desktop agent not running or firewall | start the agent, allow the port |
