# Android Architecture

Flutter UI and orchestration, native Kotlin only where Android requires it. No state-management
package, no navigation package, no HTTP package: the protocol is a plain TLS socket and the app has
exactly one user-visible flow, so a framework would add surface without benefit.

## 1. Stack (verified from the project)

| Piece | Version |
|---|---|
| Flutter | 3.47.5 (stable) |
| Dart | 3.13.4 |
| Android Gradle Plugin | 9.1.0 |
| Kotlin | 2.4.0 |
| Gradle | 9.3.1 |
| Java | 17 |
| compileSdk / targetSdk | 36 |
| minSdk | 24 (Android 7.0) |
| Runtime dependency | `crypto` (SHA-256 only) |

## 2. Layers

```
lib/
  main.dart                 runApp
  app/
    app.dart                MaterialApp, AppScope (InheritedNotifier), AppShell, PageScaffold,
                            ConnectionBanner
    theme.dart              ColorScheme, component themes, SurfaceCard/StatusPill/EmptyState
    state.dart              AppState: settings, connection, transfers, clipboard log, notifications
  core/
    net/protocol.dart       frame codec, validation, SHA-256 helpers (mirrors the Python module)
    net/client.dart         TLS socket, pinning, hello/pair, heartbeat, file streaming, acks
    platform/native.dart    typed wrapper over the two platform channels
    storage/settings.dart   PairedDevice + AppSettings JSON model and store
  features/
    onboarding/ dashboard/ devices/ clipboard/ notifications/ files/ settings/
  shared/
    format.dart             byte/time formatting
    pair_form.dart          host/port/code form with validation
```

Dependency direction is one-way: features → app state → core. `core/net` imports no Flutter, so the
same client is exercised by the Dart interoperability probe outside the UI.

## 3. State

`AppState extends ChangeNotifier` is the single source of truth: settings, connection phase, the
transfer list, clipboard history (memory only), notification log (memory only), the current notice
string, and permission status. Screens read it through `AppScope.of(context)`, an
`InheritedNotifier`, so a `notifyListeners()` rebuilds only what depends on it.

`AppShell` owns the selected tab and swaps screens in an `IndexedStack` to keep scroll positions.
`AppState` is created once by `AubCompanionApp` and disposed with the widget tree.

Deliberate omissions: no event bus, no repository interfaces with a single implementation, no
dependency-injection container. There is one implementation of each thing.

## 4. Connection lifecycle

1. `AppState.init()` resolves the app directory, loads `settings.json`, reads notification access,
   opens the `aub/notifications` event channel, drains any launch-time share, then reconnects if a
   device and token exist.
2. `CompanionClient.connect()` opens `SecureSocket` with an 8 s timeout. The `onBadCertificate`
   callback compares SHA-256 of the DER certificate with the pinned value; while pinning is empty
   (first pairing) it records the observed fingerprint instead.
3. `hello` with the stored token. Success sets phase `connected`, starts a 20 s heartbeat.
4. On failure `AppState` sets a human-readable error and schedules retries at 1, 2, 4, 8, 16, 30 s
   (six attempts, only while `autoReconnect` is on and the app is running).
5. `disconnect()` cancels the heartbeat, completes pending acks with failure, deletes inbound
   `.part` files and destroys the socket.

## 5. Native boundary

| Channel | Method | Used for |
|---|---|---|
| `aub/native` | `deviceName`, `filesDir`, `takeShare` | identity, storage root, launch share |
| | `setClipboard`, `getClipboard` | clipboard write on receipt; read only on user action |
| | `hasNotificationAccess`, `openNotificationSettings` | permission onboarding |
| | `replyToNotification` | RemoteInput reply through the original action |
| | `pickFiles`, `saveToDownloads` | SAF in and out, copied through cache/app storage |
| | `saveToken`, `loadToken`, `clearToken` | Keystore-encrypted token map |
| | `deleteFile` | removing cached share copies after a successful send |
| `aub/notifications` | event stream | `posted` / `removed` from `NotificationListenerService` |

`MainActivity` also receives `ACTION_SEND` (text and single file), copies shared content into
`cacheDir/share` on a background executor, and pushes it to Dart — or holds it until Dart asks.

## 6. File transfer implementation

Both directions stream in 64 KiB chunks and never load the whole file. Outgoing: hash → offer →
await `file.accept` (30 s) → sequential chunk frames → `file.done`. Incoming: the offer is accepted
into `<app>/incoming/<id>.part`, chunks are appended with a strict sequence and size check, and the
file is hashed and renamed only on completion. Uniqueness is resolved with `name (2).ext`.

Cancellation sends `file.abort` and stops the send loop. A dropped session deletes partial files on
both sides.

## 7. Error handling and limits

- Protocol violations from the desktop are surfaced as non-fatal errors and do not tear down the
  connection unless the desktop marks them fatal.
- Malformed frames and certificate mismatches close the connection and set an actionable message.
- All user-facing strings avoid logging or displaying clipboard/notification content.
- Structural limits (frame, clipboard, file, concurrency) live in `core/net/protocol.dart` and match
  the Python constants exactly; both are listed in `docs/NETWORK_PROTOCOL.md`.

## 8. Known architectural limitations

- **No background service.** The app connects while it is open. A permanent socket would require a
  foreground service whose declared type cannot honestly be "keep a socket alive"; the product
  instead reconnects on launch and while visible.
- **Notification forwarding depends on the Flutter engine being alive** for the event channel sink.
  The listener service may run without the UI, but events are dropped until a sink exists. This is
  an in-process relay, not a durable queue.
- **No discovery.** The user enters the desktop address; mDNS was not added because the desktop
  agent does not advertise.
- **No QR scanner.** Pairing uses the code and address; adding a camera dependency was not
  justified for one screen.
- **Single active connection.** Multiple desktops can be paired, but one is active at a time.
