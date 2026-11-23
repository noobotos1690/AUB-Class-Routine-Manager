import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';

import '../core/net/client.dart';
import '../core/net/protocol.dart';
import '../core/platform/native.dart';
import '../core/storage/settings.dart';

enum TransferDirection { incoming, outgoing }

enum TransferStatus { active, completed, failed }

class TransferRecord {
  TransferRecord({
    required this.id,
    required this.name,
    required this.size,
    required this.direction,
    this.path,
  });

  final String id;
  final String name;
  final int size;
  final TransferDirection direction;
  String? path;
  TransferStatus status = TransferStatus.active;
  int transferred = 0;
  String? failure;

  double get progress {
    if (size <= 0) return status == TransferStatus.completed ? 1 : 0;
    return (transferred / size).clamp(0.0, 1.0);
  }
}

class ClipboardEntry {
  ClipboardEntry(this.text, this.fromDesktop);

  final String text;
  final bool fromDesktop;
  final DateTime at = DateTime.now();
}

class NotificationRecord {
  NotificationRecord({
    required this.key,
    required this.app,
    required this.package,
    required this.title,
    required this.text,
  });

  final String key;
  final String app;
  final String package;
  final String title;
  final String text;
  final DateTime at = DateTime.now();
}

/// Application state shared by every screen. Networking lives in [CompanionClient];
/// this class owns settings, permissions and presentation-ready lists.
class AppState extends ChangeNotifier {
  AppState({NativeBridge? native}) : _native = native ?? NativeBridge();

  static const String appVersion = '1.0.0';

  final NativeBridge _native;
  SettingsStore? _store;
  CompanionClient? _client;
  StreamSubscription<Map<String, dynamic>>? _nativeEvents;
  Timer? _retryTimer;
  int _retryAttempt = 0;
  Directory? _incomingDirectory;
  String? _pendingShare;

  AppSettings settings = AppSettings();
  bool loading = true;
  String deviceName = 'Android device';
  ConnectionPhase phase = ConnectionPhase.idle;
  String? connectionError;
  String? desktopName;
  bool notificationAccess = false;
  String? notice;
  final List<TransferRecord> transfers = <TransferRecord>[];
  final List<ClipboardEntry> clipboardHistory = <ClipboardEntry>[];
  final List<NotificationRecord> notificationLog = <NotificationRecord>[];

  bool get connected => phase == ConnectionPhase.connected;
  bool get needsOnboarding => !settings.onboarded || settings.activeDevice == null;
  PairedDevice? get activeDevice => settings.activeDevice;
  bool get clipboardSyncing => connected && settings.clipboardEnabled;

  Future<void> init() async {
    final base = await _native.filesDirectory();
    final directory = Directory(base.isEmpty ? Directory.systemTemp.path : base);
    await directory.create(recursive: true);
    _store = SettingsStore(directory);
    settings = await _store!.load();
    deviceName = await _native.deviceName();
    notificationAccess = await _native.hasNotificationAccess();
    _incomingDirectory = Directory('${directory.path}/incoming');
    await _incomingDirectory!.create(recursive: true);

    _nativeEvents = _native.notifications().listen(_onNativeNotification);
    _native.onShare(_onShareIntent);
    final launchShare = await _native.takeShare();
    if (launchShare != null) _onShareIntent(launchShare);

    loading = false;
    notifyListeners();
    await _reconnectIfPossible();
  }

  // -- pairing and connection --------------------------------------------

  Future<void> pair({
    required String host,
    required int port,
    required String code,
  }) async {
    final directory = _incomingDirectory;
    if (directory == null) throw ProtocolError('Storage is not ready yet');

    await _client?.disconnect();
    final client = CompanionClient(
      incomingDirectory: directory,
      fingerprint: '',
      onPhase: _onPhase,
      onEvent: _onEvent,
    );
    _client = client;
    connectionError = null;
    notifyListeners();

    final result = await client.pair(
      host: host,
      port: port,
      code: code,
      deviceName: deviceName,
    );
    client.fingerprint = client.seenFingerprint ?? result.fingerprint;

    final device = PairedDevice(
      clientId: result.clientId,
      name: result.desktopName,
      host: host,
      port: port,
      fingerprint: client.fingerprint,
      lastSeen: DateTime.now(),
    );
    settings.devices = [
      device,
      ...settings.devices.where((existing) => existing.clientId != device.clientId),
    ];
    settings.activeDeviceId = device.clientId;
    await _setToken(device.clientId, result.token);
    await _persist();
    desktopName = result.desktopName;
    phase = ConnectionPhase.connected;
    notifyListeners();
  }

  Future<void> _reconnectIfPossible() async {
    final device = settings.activeDevice;
    if (device == null) return;
    final token = await _tokenFor(device.clientId);
    if (token == null) return;
    await _connect(device, token);
  }

  Future<void> connectActive() async {
    final device = settings.activeDevice;
    if (device == null) return;
    final token = await _tokenFor(device.clientId);
    if (token == null) {
      connectionError = 'The pairing token is missing. Pair this desktop again.';
      phase = ConnectionPhase.error;
      notifyListeners();
      return;
    }
    await _connect(device, token);
  }

  Future<void> _connect(PairedDevice device, String token) async {
    final directory = _incomingDirectory;
    if (directory == null) return;

    await _client?.disconnect();
    final client = CompanionClient(
      incomingDirectory: directory,
      fingerprint: device.fingerprint,
      onPhase: _onPhase,
      onEvent: _onEvent,
    );
    _client = client;
    connectionError = null;
    try {
      await client.connect(host: device.host, port: device.port, token: token);
      desktopName = device.name;
      _retryAttempt = 0;
      _touch(device);
      await _flushPendingShare();
    } catch (error) {
      connectionError = error is ProtocolError
          ? error.message
          : 'Could not connect to ${device.host}. Check that the desktop agent is running.';
      phase = ConnectionPhase.error;
      _scheduleRetry();
    }
    notifyListeners();
  }

  Future<void> disconnect() async {
    _retryTimer?.cancel();
    _retryAttempt = 0;
    await _client?.disconnect();
    phase = ConnectionPhase.idle;
    notifyListeners();
  }

  Future<void> forgetDevice(String clientId) async {
    settings.devices.removeWhere((device) => device.clientId == clientId);
    if (settings.activeDeviceId == clientId) {
      settings.activeDeviceId =
          settings.devices.isEmpty ? null : settings.devices.first.clientId;
    }
    await _setToken(clientId, null);
    if (settings.devices.isEmpty) {
      await disconnect();
      settings.onboarded = false;
    }
    await _persist();
  }

  void finishOnboarding() {
    settings.onboarded = true;
    _persist();
  }

  void _touch(PairedDevice device) {
    final index = settings.devices.indexWhere((d) => d.clientId == device.clientId);
    if (index == -1) return;
    settings.devices[index] = PairedDevice(
      clientId: device.clientId,
      name: device.name,
      host: device.host,
      port: device.port,
      fingerprint: device.fingerprint,
      lastSeen: DateTime.now(),
    );
    unawaited(_persist(silent: true));
  }

  // -- phase and events --------------------------------------------------

  void _onPhase(ConnectionPhase next, String? detail) {
    phase = next;
    if (next == ConnectionPhase.connected) {
      connectionError = null;
      _retryTimer?.cancel();
      _retryAttempt = 0;
    } else if (next == ConnectionPhase.error) {
      connectionError = detail;
      _scheduleRetry();
    }
    notifyListeners();
  }

  void _scheduleRetry() {
    if (!settings.autoReconnect || settings.activeDevice == null) return;
    if (_retryAttempt >= 6) return;
    final seconds = <int>[1, 2, 4, 8, 16, 30][_retryAttempt.clamp(0, 5)];
    _retryAttempt++;
    _retryTimer?.cancel();
    _retryTimer = Timer(Duration(seconds: seconds), () {
      if (!connected && settings.autoReconnect) unawaited(connectActive());
    });
  }

  Future<void> _onEvent(Map<String, dynamic> event) async {
    switch (event['type']) {
      case 'clip.set':
        final text = event['text']?.toString() ?? '';
        if (text.isEmpty || !settings.clipboardEnabled) return;
        await _native.setClipboard(text);
        clipboardHistory.insert(0, ClipboardEntry(text, true));
        if (clipboardHistory.length > 20) clipboardHistory.removeLast();
        notice = 'Clipboard updated from the desktop';
        notifyListeners();
      case 'url.set':
        final url = event['url']?.toString() ?? '';
        if (url.isEmpty) return;
        await _native.setClipboard(url);
        clipboardHistory.insert(0, ClipboardEntry(url, true));
        notice = 'URL received from the desktop';
        notifyListeners();
      case 'transfer.progress':
        final id = event['transfer_id']?.toString() ?? '';
        for (final transfer in transfers) {
          if (transfer.id == id) {
            transfer.transferred = (event['written'] as num?)?.toInt() ?? transfer.transferred;
            notifyListeners();
            break;
          }
        }
      case 'file.received':
        final name = event['name']?.toString() ?? 'file';
        final path = event['path']?.toString();
        final size = (event['size'] as num?)?.toInt() ?? 0;
        transfers.insert(
          0,
          TransferRecord(
            id: path ?? name,
            name: name,
            size: size,
            direction: TransferDirection.incoming,
            path: path,
          )
            ..status = TransferStatus.completed
            ..transferred = size,
        );
        notice = 'Received $name';
        notifyListeners();
      case 'file.failed':
        final reason = event['reason']?.toString() ?? 'Transfer failed';
        notice = reason;
        notifyListeners();
      case 'notif.reply.request':
        final requestId = event['id']?.toString() ?? '';
        final key = event['key']?.toString() ?? '';
        final text = event['text']?.toString() ?? '';
        final sent = await _native.replyToNotification(key, text);
        _client?.sendReplyResult(
          requestId,
          sent,
          reason: sent ? null : 'This notification has no reply action',
        );
        notice = sent ? 'Reply sent from the desktop' : 'That notification cannot be replied to';
        notifyListeners();
      case 'error':
        connectionError = event['message']?.toString();
        notifyListeners();
    }
  }

  // -- clipboard ---------------------------------------------------------

  Future<void> sendClipboardNow() async {
    final text = await _native.clipboardText();
    if (text == null || text.trim().isEmpty) {
      notice = 'The clipboard is empty or Android will not share it right now.';
      notifyListeners();
      return;
    }
    await sendText(text);
  }

  Future<void> sendText(String text) async {
    if (text.isEmpty) return;
    if (!connected) {
      _pendingShare = text;
      notice = 'Saved. It will be sent when a desktop connects.';
      notifyListeners();
      return;
    }
    final ok = looksLikeUrl(text)
        ? await _client!.sendUrl(text)
        : await _client!.sendClipboard(text);
    if (ok) {
      clipboardHistory.insert(0, ClipboardEntry(text, false));
      if (clipboardHistory.length > 20) clipboardHistory.removeLast();
      notice = looksLikeUrl(text) ? 'URL sent' : 'Clipboard sent';
    } else {
      notice = 'The desktop did not accept that item.';
    }
    notifyListeners();
  }

  Future<void> copyToClipboard(String text) async {
    await _native.setClipboard(text);
    notice = 'Copied';
    notifyListeners();
  }

  Future<void> shareText(String text) => _native.shareText(text);

  Future<void> _flushPendingShare() async {
    final pending = _pendingShare;
    if (pending == null) return;
    _pendingShare = null;
    await sendText(pending);
  }

  // -- files -------------------------------------------------------------

  Future<void> pickAndSendFiles() async {
    final picked = await _native.pickFiles();
    for (final file in picked) {
      await sendFile(File(file.path), deleteAfter: true);
    }
  }

  Future<void> sendFile(File file, {bool deleteAfter = false}) async {
    final record = TransferRecord(
      id: newTransferIdHex(),
      name: file.uri.pathSegments.last,
      size: await file.length(),
      direction: TransferDirection.outgoing,
      path: file.path,
    );
    transfers.insert(0, record);
    notifyListeners();

    try {
      final ok = await _client?.sendFile(
            file,
            transferId: record.id,
            onProgress: (sent, total) {
              record.transferred = sent;
              notifyListeners();
            },
          ) ??
          false;
      record.status = ok ? TransferStatus.completed : TransferStatus.failed;
      record.failure = ok ? null : 'The transfer was cancelled or refused.';
      if (ok) record.transferred = record.size;
    } catch (error) {
      record.status = TransferStatus.failed;
      record.failure = error is ProtocolError ? error.message : 'Transfer failed.';
    } finally {
      if (deleteAfter && record.status == TransferStatus.completed) {
        await _native.deleteFile(file.path);
        record.path = null;
      }
    }
    notifyListeners();
  }

  void cancelTransfer(TransferRecord record) {
    if (record.direction == TransferDirection.outgoing) {
      _client?.cancelTransfer(record.id);
      record.status = TransferStatus.failed;
      record.failure = 'Cancelled';
      notifyListeners();
    }
  }

  Future<void> retryTransfer(TransferRecord record) async {
    final path = record.path;
    if (path == null) return;
    final file = File(path);
    if (!await file.exists()) {
      notice = 'The original file is no longer available.';
      notifyListeners();
      return;
    }
    transfers.remove(record);
    await sendFile(file);
  }

  Future<void> saveReceivedFile(TransferRecord record) async {
    final path = record.path;
    if (path == null) return;
    final name = await _native.saveToDownloads(path: path, name: record.name);
    notice = name == null ? 'Save cancelled' : 'Saved $name';
    notifyListeners();
  }

  // -- notifications -----------------------------------------------------

  Future<void> refreshNotificationAccess() async {
    notificationAccess = await _native.hasNotificationAccess();
    notifyListeners();
  }

  Future<void> openNotificationSettings() => _native.openNotificationSettings();

  Future<void> setNotificationsEnabled(bool enabled) async {
    if (enabled) {
      notificationAccess = await _native.hasNotificationAccess();
      if (!notificationAccess) {
        notice = 'Grant notification access first; Android keeps this switch under your control.';
        notifyListeners();
        return;
      }
    }
    settings.notificationsEnabled = enabled;
    await _persist();
  }

  Future<void> setRedactNotifications(bool value) async {
    settings.redactNotificationText = value;
    await _persist();
  }

  Future<void> toggleBlockedPackage(String package) async {
    if (settings.blockedPackages.contains(package)) {
      settings.blockedPackages.remove(package);
    } else {
      settings.blockedPackages.add(package);
    }
    await _persist();
  }

  void _onNativeNotification(Map<String, dynamic> event) {
    final key = event['key']?.toString() ?? '';
    if (key.isEmpty) return;
    if (event['event'] == 'removed') {
      _client?.sendNotificationRemoved(key);
      return;
    }
    if (event['event'] != 'posted' || !settings.notificationsEnabled) return;

    final package = event['package']?.toString() ?? '';
    if (settings.blockedPackages.contains(package)) return;

    final redact = settings.redactNotificationText;
    _client?.sendNotification(<String, Object?>{
      'key': key,
      'app': event['app']?.toString() ?? '',
      'package': package,
      'title': redact ? '' : event['title']?.toString() ?? '',
      'text': redact ? '' : event['text']?.toString() ?? '',
      'posted_at': ((event['postedAt'] as num?)?.toInt() ?? 0) / 1000,
      'has_reply': !redact && event['hasReply'] == true,
    });

    notificationLog.insert(
      0,
      NotificationRecord(
        key: key,
        app: event['app']?.toString() ?? package,
        package: package,
        title: redact ? 'Content hidden' : event['title']?.toString() ?? '',
        text: redact ? '' : event['text']?.toString() ?? '',
      ),
    );
    if (notificationLog.length > 50) notificationLog.removeLast();
    notifyListeners();
  }

  // -- sharing -----------------------------------------------------------

  Future<void> _onShareIntent(Map<String, dynamic> share) async {
    final kind = share['kind']?.toString();
    if (kind == 'text' || kind == 'url') {
      await sendText(share['text']?.toString() ?? '');
      return;
    }
    if (kind == 'file') {
      final path = share['path']?.toString();
      if (path == null) return;
      await sendFile(File(path), deleteAfter: true);
    }
  }

  // -- preferences -------------------------------------------------------

  Future<void> setClipboardEnabled(bool value) async {
    settings.clipboardEnabled = value;
    await _persist();
  }

  Future<void> setAutoReconnect(bool value) async {
    settings.autoReconnect = value;
    await _persist();
  }

  Future<void> setDarkMode(bool value) async {
    settings.darkMode = value;
    await _persist();
  }

  void clearNotice() {
    notice = null;
  }

  Future<void> _persist({bool silent = false}) async {
    await _store?.save(settings);
    if (!silent) notifyListeners();
  }

  // -- secure token storage ---------------------------------------------

  Future<Map<String, String>> _tokens() async {
    final raw = await _native.loadToken();
    if (raw == null || raw.isEmpty) return <String, String>{};
    try {
      final decoded = jsonDecode(raw);
      if (decoded is Map) {
        return decoded.map((key, value) => MapEntry(key.toString(), value.toString()));
      }
    } on FormatException {
      return <String, String>{};
    }
    return <String, String>{};
  }

  Future<String?> _tokenFor(String clientId) async => (await _tokens())[clientId];

  Future<void> _setToken(String clientId, String? token) async {
    final tokens = await _tokens();
    if (token == null) {
      tokens.remove(clientId);
    } else {
      tokens[clientId] = token;
    }
    await _native.saveToken(jsonEncode(tokens));
  }

  @override
  void dispose() {
    _retryTimer?.cancel();
    _nativeEvents?.cancel();
    unawaited(_client?.disconnect() ?? Future<void>.value());
    super.dispose();
  }
}
