import 'dart:async';

import 'package:flutter/services.dart';

class PickedFile {
  PickedFile({required this.name, required this.path, required this.size});

  final String name;
  final String path;
  final int size;

  static PickedFile? fromMap(Object? value) {
    if (value is! Map) return null;
    final path = value['path']?.toString();
    final name = value['name']?.toString();
    if (path == null || name == null) return null;
    return PickedFile(
      name: name,
      path: path,
      size: (value['size'] as num?)?.toInt() ?? 0,
    );
  }
}

/// The only place that talks to the Kotlin side.
class NativeBridge {
  static const MethodChannel _channel = MethodChannel('aub/native');
  static const EventChannel _notifications = EventChannel('aub/notifications');

  Future<String> deviceName() async =>
      (await _channel.invokeMethod<String>('deviceName')) ?? 'Android device';

  Future<String> filesDirectory() async =>
      (await _channel.invokeMethod<String>('filesDir')) ?? '';

  Future<Map<String, dynamic>?> takeShare() async {
    final value = await _channel.invokeMethod<Object?>('takeShare');
    if (value is Map) return Map<String, dynamic>.from(value);
    return null;
  }

  void onShare(void Function(Map<String, dynamic>) handler) {
    _channel.setMethodCallHandler((call) async {
      if (call.method == 'onShare' && call.arguments is Map) {
        handler(Map<String, dynamic>.from(call.arguments as Map));
      }
      return null;
    });
  }

  Future<bool> setClipboard(String text) async =>
      await _channel.invokeMethod<bool>('setClipboard', {'text': text}) ?? false;

  Future<String?> clipboardText() =>
      _channel.invokeMethod<String>('getClipboard');

  Future<bool> shareText(String text) async =>
      await _channel.invokeMethod<bool>('shareText', {'text': text}) ?? false;

  Future<bool> hasNotificationAccess() async =>
      await _channel.invokeMethod<bool>('hasNotificationAccess') ?? false;

  Future<void> openNotificationSettings() =>
      _channel.invokeMethod<void>('openNotificationSettings');

  Future<bool> replyToNotification(String key, String text) async =>
      await _channel.invokeMethod<bool>('replyToNotification', {
        'key': key,
        'text': text,
      }) ??
      false;

  Future<List<PickedFile>> pickFiles() async {
    final value = await _channel.invokeMethod<List<Object?>>('pickFiles');
    if (value == null) return const [];
    return value.map(PickedFile.fromMap).whereType<PickedFile>().toList();
  }

  Future<String?> saveToDownloads({required String path, required String name}) =>
      _channel.invokeMethod<String>('saveToDownloads', {'path': path, 'name': name});

  Future<void> saveToken(String value) =>
      _channel.invokeMethod<void>('saveToken', {'value': value});

  Future<String?> loadToken() => _channel.invokeMethod<String>('loadToken');

  Future<void> clearToken() => _channel.invokeMethod<void>('clearToken');

  Future<void> deleteFile(String path) =>
      _channel.invokeMethod<void>('deleteFile', {'path': path});

  Stream<Map<String, dynamic>> notifications() => _notifications
      .receiveBroadcastStream()
      .map((event) => Map<String, dynamic>.from(event as Map));
}
