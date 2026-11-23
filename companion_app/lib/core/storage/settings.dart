import 'dart:convert';
import 'dart:io';

class PairedDevice {
  PairedDevice({
    required this.clientId,
    required this.name,
    required this.host,
    required this.port,
    required this.fingerprint,
    required this.lastSeen,
  });

  final String clientId;
  final String name;
  final String host;
  final int port;
  final String fingerprint;
  final DateTime lastSeen;

  Map<String, Object?> toJson() => <String, Object?>{
        'client_id': clientId,
        'name': name,
        'host': host,
        'port': port,
        'fingerprint': fingerprint,
        'last_seen': lastSeen.toIso8601String(),
      };

  static PairedDevice? fromJson(Object? value) {
    if (value is! Map) return null;
    final clientId = value['client_id']?.toString();
    final host = value['host']?.toString();
    if (clientId == null || host == null) return null;
    return PairedDevice(
      clientId: clientId,
      name: value['name']?.toString() ?? 'Windows PC',
      host: host,
      port: (value['port'] as num?)?.toInt() ?? 8765,
      fingerprint: value['fingerprint']?.toString() ?? '',
      lastSeen: DateTime.tryParse(value['last_seen']?.toString() ?? '') ?? DateTime.now(),
    );
  }
}

class AppSettings {
  AppSettings({
    this.devices = const <PairedDevice>[],
    this.activeDeviceId,
    this.clipboardEnabled = true,
    this.notificationsEnabled = false,
    this.redactNotificationText = false,
    this.blockedPackages = const <String>{},
    this.autoReconnect = true,
    this.darkMode = true,
    this.onboarded = false,
  });

  List<PairedDevice> devices;
  String? activeDeviceId;
  bool clipboardEnabled;
  bool notificationsEnabled;
  bool redactNotificationText;
  Set<String> blockedPackages;
  bool autoReconnect;
  bool darkMode;
  bool onboarded;

  PairedDevice? get activeDevice {
    if (devices.isEmpty) return null;
    final id = activeDeviceId;
    for (final device in devices) {
      if (device.clientId == id) return device;
    }
    return devices.first;
  }

  Map<String, Object?> toJson() => <String, Object?>{
        'version': 1,
        'devices': devices.map((d) => d.toJson()).toList(),
        'active_device': activeDeviceId,
        'clipboard_enabled': clipboardEnabled,
        'notifications_enabled': notificationsEnabled,
        'redact_notification_text': redactNotificationText,
        'blocked_packages': blockedPackages.toList(),
        'auto_reconnect': autoReconnect,
        'dark_mode': darkMode,
        'onboarded': onboarded,
      };

  static AppSettings fromJson(Map<String, dynamic> json) {
    final devices = (json['devices'] as List? ?? const [])
        .map(PairedDevice.fromJson)
        .whereType<PairedDevice>()
        .toList();
    return AppSettings(
      devices: devices,
      activeDeviceId: json['active_device']?.toString(),
      clipboardEnabled: json['clipboard_enabled'] != false,
      notificationsEnabled: json['notifications_enabled'] == true,
      redactNotificationText: json['redact_notification_text'] == true,
      blockedPackages:
          (json['blocked_packages'] as List? ?? const []).map((e) => e.toString()).toSet(),
      autoReconnect: json['auto_reconnect'] != false,
      darkMode: json['dark_mode'] != false,
      onboarded: json['onboarded'] == true,
    );
  }
}

class SettingsStore {
  SettingsStore(this.directory);

  final Directory directory;
  File get _file => File('${directory.path}/settings.json');

  Future<AppSettings> load() async {
    try {
      if (!await _file.exists()) return AppSettings();
      final decoded = jsonDecode(await _file.readAsString());
      if (decoded is Map<String, dynamic>) return AppSettings.fromJson(decoded);
      if (decoded is Map) return AppSettings.fromJson(Map<String, dynamic>.from(decoded));
    } on FormatException {
      return AppSettings();
    }
    return AppSettings();
  }

  Future<void> save(AppSettings settings) async {
    await directory.create(recursive: true);
    await _file.writeAsString(jsonEncode(settings.toJson()), flush: true);
  }
}
