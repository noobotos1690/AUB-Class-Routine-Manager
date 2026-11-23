import 'dart:convert';
import 'dart:typed_data';

import 'package:aub_companion/core/net/protocol.dart';
import 'package:aub_companion/core/storage/settings.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('framing', () {
    test('json frames round-trip with unicode and newlines', () {
      final frame = encodeJsonFrame(<String, Object?>{
        'type': 'clip.set',
        'text': 'héllo\nworld ✓',
      });
      final parser = FrameParser()..add(frame);
      final parsed = parser.next();
      expect(parsed, isNotNull);
      expect(parsed!.kind, frameJson);
      final message = jsonDecode(utf8.decode(parsed.body)) as Map<String, dynamic>;
      expect(message['text'], 'héllo\nworld ✓');
    });

    test('parser waits for a full frame delivered in pieces', () {
      final frame = encodeJsonFrame(<String, Object?>{'type': 'ping'});
      final parser = FrameParser()..add(frame.sublist(0, 3));
      expect(parser.next(), isNull);
      parser.add(frame.sublist(3));
      expect(parser.next()?.kind, frameJson);
      expect(parser.next(), isNull);
    });

    test('oversized messages are refused', () {
      expect(
        () => encodeJsonFrame(<String, Object?>{
          'type': 'clip.set',
          'text': 'x' * (maxFrameBytes + 10),
        }),
        throwsA(isA<ProtocolError>()),
      );
    });

    test('binary chunks carry a 16-byte id and big-endian sequence', () {
      final id = newTransferIdHex();
      final frame = encodeChunkFrame(id, 3, Uint8List.fromList(<int>[1, 2, 3]));
      final parsed = (FrameParser()..add(frame)).next()!;
      expect(parsed.kind, frameBinary);
      final chunk = parseChunk(parsed.body);
      expect(chunk.transferId, id);
      expect(chunk.sequence, 3);
      expect(chunk.data, <int>[1, 2, 3]);
    });

    test('short transfer ids are rejected', () {
      expect(
        () => encodeChunkFrame('abcd', 0, Uint8List(1)),
        throwsA(isA<ProtocolError>()),
      );
    });
  });

  group('validation', () {
    test('only http and https urls are accepted', () {
      expect(isValidUrl('https://example.com/a?b=1'), isTrue);
      expect(isValidUrl('http://192.168.0.4/'), isTrue);
      expect(isValidUrl('javascript:alert(1)'), isFalse);
      expect(isValidUrl('file:///sdcard/secret'), isFalse);
      expect(isValidUrl('intent://scan/#Intent;end'), isFalse);
      expect(isValidUrl('https://'), isFalse);
      expect(isValidUrl('relative/path'), isFalse);
    });

    test('file names cannot escape the incoming directory', () {
      expect(safeFileName('../../evil.txt'), 'evil.txt');
      expect(safeFileName(r'..\..\evil.txt'), 'evil.txt');
      expect(safeFileName('   '), 'shared-file');
      expect(safeFileName('a' * 400).length, 200);
    });

    test('text digests are stable sha256 hex', () {
      expect(textDigest('abc'), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
    });
  });

  group('settings', () {
    test('round-trip keeps devices and preferences', () {
      final device = PairedDevice(
        clientId: 'abc123',
        name: 'DESKTOP-7',
        host: '192.168.0.14',
        port: 8765,
        fingerprint: 'f' * 64,
        lastSeen: DateTime.parse('2026-11-12T10:00:00Z'),
      );
      final settings = AppSettings(
        devices: <PairedDevice>[device],
        activeDeviceId: 'abc123',
        notificationsEnabled: true,
        blockedPackages: <String>{'com.example.chat'},
        darkMode: false,
      );

      final restored = AppSettings.fromJson(
        jsonDecode(jsonEncode(settings.toJson())) as Map<String, dynamic>,
      );

      expect(restored.devices, hasLength(1));
      expect(restored.devices.first.host, '192.168.0.14');
      expect(restored.devices.first.port, 8765);
      expect(restored.activeDevice?.clientId, 'abc123');
      expect(restored.notificationsEnabled, isTrue);
      expect(restored.blockedPackages, contains('com.example.chat'));
      expect(restored.darkMode, isFalse);
    });

    test('missing device in an active id falls back to the first device', () {
      final settings = AppSettings(
        devices: <PairedDevice>[
          PairedDevice(
            clientId: 'one',
            name: 'PC',
            host: '10.0.0.2',
            port: 8765,
            fingerprint: 'a' * 64,
            lastSeen: DateTime.now(),
          ),
        ],
        activeDeviceId: 'missing',
      );
      expect(settings.activeDevice?.clientId, 'one');
    });
  });
}
