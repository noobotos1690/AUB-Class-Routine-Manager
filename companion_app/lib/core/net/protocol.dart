import 'dart:convert';
import 'dart:math';
import 'dart:typed_data';

import 'package:crypto/crypto.dart';

/// Wire format for the AUB Companion channel. Mirrors
/// `aub_routine/companion/protocol.py` and `docs/NETWORK_PROTOCOL.md`.
class ProtocolError implements Exception {
  ProtocolError(this.message);

  final String message;

  @override
  String toString() => message;
}

const int protocolVersion = 1;
const int frameJson = 1;
const int frameBinary = 2;
const int maxFrameBytes = 1 << 20;
const int maxClipboardChars = 512 * 1024;
const int maxUrlChars = 2048;
const int chunkBytes = 64 * 1024;
const Duration heartbeatInterval = Duration(seconds: 20);
const Duration requestTimeout = Duration(seconds: 15);

class Frame {
  Frame(this.kind, this.body);

  final int kind;
  final Uint8List body;
}

Uint8List _wrap(int kind, List<int> body) {
  final out = Uint8List(5 + body.length);
  final header = ByteData.sublistView(out, 0, 5);
  header.setUint32(0, body.length, Endian.big);
  header.setUint8(4, kind);
  out.setRange(5, 5 + body.length, body);
  return out;
}

Uint8List encodeJsonFrame(Map<String, Object?> message) {
  final body = utf8.encode(jsonEncode(message));
  if (body.length > maxFrameBytes) {
    throw ProtocolError('Message exceeds the 1 MiB frame limit');
  }
  return _wrap(frameJson, body);
}

Uint8List encodeChunkFrame(String transferIdHex, int sequence, List<int> payload) {
  final id = hexToBytes(transferIdHex);
  if (id.length != 16) {
    throw ProtocolError('Transfer id must be 16 bytes');
  }
  final body = Uint8List(20 + payload.length);
  body.setRange(0, 16, id);
  ByteData.sublistView(body, 16, 20).setUint32(0, sequence, Endian.big);
  body.setRange(20, 20 + payload.length, payload);
  return _wrap(frameBinary, body);
}

class Chunk {
  Chunk(this.transferId, this.sequence, this.data);

  final String transferId;
  final int sequence;
  final Uint8List data;
}

Chunk parseChunk(Uint8List body) {
  if (body.length < 20) {
    throw ProtocolError('Chunk frame is too short');
  }
  final id = bytesToHex(body.sublist(0, 16));
  final sequence = ByteData.sublistView(body, 16, 20).getUint32(0, Endian.big);
  return Chunk(id, sequence, Uint8List.sublistView(body, 20));
}

/// Incremental parser for the 4-byte length / 1-byte kind framing.
class FrameParser {
  final List<int> _buffer = <int>[];

  void add(List<int> data) => _buffer.addAll(data);

  Frame? next() {
    if (_buffer.length < 5) return null;
    final header = ByteData.sublistView(Uint8List.fromList(_buffer.sublist(0, 5)));
    final length = header.getUint32(0, Endian.big);
    final kind = header.getUint8(4);
    if (length <= 0 || length > maxFrameBytes) {
      throw ProtocolError('Invalid frame length $length');
    }
    if (_buffer.length < 5 + length) return null;
    final body = Uint8List.fromList(_buffer.sublist(5, 5 + length));
    _buffer.removeRange(0, 5 + length);
    return Frame(kind, body);
  }
}

String sha256Hex(List<int> bytes) => sha256.convert(bytes).toString();

String textDigest(String text) => sha256Hex(utf8.encode(text));

String bytesToHex(List<int> bytes) =>
    bytes.map((b) => b.toRadixString(16).padLeft(2, '0')).join();

String newTransferIdHex() {
  final random = Random.secure();
  return bytesToHex(List<int>.generate(16, (_) => random.nextInt(256)));
}

Uint8List hexToBytes(String hex) {
  if (hex.length.isOdd) throw ProtocolError('Odd-length hex string');
  final out = Uint8List(hex.length ~/ 2);
  for (var i = 0; i < out.length; i++) {
    out[i] = int.parse(hex.substring(i * 2, i * 2 + 2), radix: 16);
  }
  return out;
}

bool isValidUrl(String value) {
  if (value.isEmpty || value.length > maxUrlChars) return false;
  final uri = Uri.tryParse(value);
  if (uri == null) return false;
  return (uri.scheme == 'http' || uri.scheme == 'https') && uri.host.isNotEmpty;
}

bool looksLikeUrl(String value) {
  final trimmed = value.trim();
  if (!isValidUrl(trimmed)) return false;
  return trimmed.startsWith('http://') || trimmed.startsWith('https://');
}

String safeFileName(String name) {
  final base = name.replaceAll('\\', '/').split('/').last.trim();
  final cleaned = String.fromCharCodes(
    base.codeUnits.where((unit) => unit >= 32 && !'<>:"|?*'.contains(String.fromCharCode(unit))),
  ).replaceFirst(RegExp(r'^\.+'), '');
  final usable = cleaned.isEmpty ? 'shared-file' : cleaned;
  return usable.length > 200 ? usable.substring(0, 200) : usable;
}

String requireString(Map<String, dynamic> message, String key, {int? limit}) {
  final value = message[key];
  if (value is! String || value.isEmpty) {
    throw ProtocolError("'$key' must be a non-empty string");
  }
  if (limit != null && value.length > limit) {
    throw ProtocolError("'$key' is too long");
  }
  return value;
}
