# Build and Install

## 1. What you get

| Artifact | Path |
|---|---|
| Android APK (release, universal) | `companion_app/build/app/outputs/flutter-apk/app-release.apk` |
| Flutter project | `companion_app/` |
| Desktop agent | `aub_routine/companion/` (runs with the existing Python environment) |
| Protocol contract | `docs/NETWORK_PROTOCOL.md` |

APK size at build time: 50,544,806 bytes (48.2 MiB). It contains arm64-v8a, armeabi-v7a and x86_64
code; there is no app bundle or Play signing configuration.

## 2. Requirements

Desktop:

- Windows 10/11, Python 3.10–3.13 (the project venv uses 3.12.2)
- `openssl` on `PATH` (used once to create the desktop certificate; Git for Windows provides it)
- The existing dependencies in `requirements.txt`; the agent adds none

Android build:

- Flutter 3.47.5 / Dart 3.13.4
- Android SDK 36, build tools installed
- JDK 17 (Temurin 17.0.20 was used)
- `minSdk 24` (Android 7.0), `targetSdk 36`

## 3. Start the desktop agent

```bash
python -m aub_routine.companion --port 8765
```

First run creates `companion-cert.pem` and `companion-key.pem` under the app data directory
(`%LOCALAPPDATA%\AUB Class Routine Manager\companion` by default, or `data/companion` in a source
checkout). It then prints:

```
  AUB Class Routine Manager — phone companion
  Listening on 0.0.0.0:8765
  Pairing code: 418702   (valid 3 minutes)
  Fingerprint : 4F:2A:…:9C
  Pairing URI : aubcomp://pair?host=192.168.0.14&port=8765&fp=…&code=418702
```

Options: `--host`, `--port`, `--no-clipboard` (do not mirror the Windows clipboard).
Stop with Ctrl+C.

If Windows Firewall prompts, allow the Python process on **private** networks. Public-profile
blocking is expected and is not a bug.

## 4. Build the Android app

```bash
cd companion_app
flutter pub get
flutter analyze
flutter test
flutter build apk --release
```

Output: `build/app/outputs/flutter-apk/app-release.apk`.

The release build is signed with the debug key (Flutter template default). That is fine for local
installation; publishing to a store requires a real signing config.

## 5. Install

With a device connected over USB and debugging enabled:

```bash
adb install -r build/app/outputs/flutter-apk/app-release.apk
```

Or copy the APK to the phone and open it, allowing install from the file manager when prompted.

## 6. Pair and use

1. Start the desktop agent so a six-digit code appears.
2. On the phone, open **AUB Companion** → enter the address, port (8765) and code.
3. Grant notification access if you want alerts forwarded (Settings → Notifications → Device & app
   notifications → AUB Companion). Everything else works without it.
4. Use the Clipboard, Alerts, Files and Home tabs.

Both devices must be on the same network. The phone does not use a cloud relay; if it cannot route
to the desktop address, the connection fails with a message naming the address.

## 7. Updating and removing

- **Update the app:** rebuild and `adb install -r` again. Settings, pairings and tokens survive.
- **Re-pair after reinstalling the desktop agent elsewhere:** delete the old device from the phone
  (Devices → Forget) and pair again; the old certificate no longer matches.
- **Unpair:** Devices → Forget removes the phone's token. To revoke from the desktop, delete the
  entry in `devices.json` (no desktop UI for this yet).
- **Uninstall:** removes the Keystore-wrapped token, settings and files held in app storage.

## 8. Supported Android versions

Android 7.0 (API 24) and newer. Notifications require API 24+ for `RemoteInput` (introduced in 20)
and the listener service; clipboard restrictions from API 29 are handled by design, not by version
checks.

## 9. Troubleshooting

| Problem | Check |
|---|---|
| `Pairing failed` with a timeout | desktop agent running, same network, firewall, correct IP |
| `certificate does not match` | the desktop cert was regenerated; forget the device and pair again |
| `Connection refused` | port mismatch (`--port`) or agent not listening |
| Clipboard from PC never arrives | app open, clipboard sync enabled, desktop not sending binary content |
| Files fail with checksum mismatch | disk or network corruption; retry; the partial file is discarded |
| Build fails on `MethodCall` | ensure Kotlin imports `io.flutter.plugin.common.MethodCall` (fixed in this tree) |
| Gradle cannot find the SDK | `flutter doctor -v`, then set `sdk.dir` in `companion_app/android/local.properties` |

## 10. Known deployment limitation

The desktop side currently runs as a command-line process. The Kivy app is unchanged and does not
start or display the companion; pairing codes are shown in the terminal. A desktop UI panel that
starts the agent, shows the code and lists paired devices is the natural next step, and no Kivy
changes have been made for it.
