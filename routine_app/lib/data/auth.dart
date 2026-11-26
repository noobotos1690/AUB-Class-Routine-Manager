import 'dart:convert';
import 'dart:math';
import 'dart:typed_data';

import 'package:crypto/crypto.dart';

/// PBKDF2-HMAC-SHA256, 600k iterations — same storage format as the desktop
/// app: `pbkdf2_sha256$600000$<b64salt>$<b64hash>`.
const int _iterations = 600000;
const int _saltBytes = 16;
const int _dkLen = 32;

List<int> _hmac(List<int> key, List<int> message) {
  var k = key;
  if (k.length > 64) k = sha256.convert(k).bytes;
  final pad = List<int>.generate(64, (i) => (i < k.length ? k[i] : 0));
  final inner = List<int>.generate(64, (i) => pad[i] ^ 0x36);
  final outer = List<int>.generate(64, (i) => pad[i] ^ 0x5c);
  final innerHash = sha256.convert([...inner, ...message]).bytes;
  return sha256.convert([...outer, ...innerHash]).bytes;
}

Uint8List _pbkdf2(String password, Uint8List salt, int iterations, int dkLen) {
  const hLen = 32;
  final blocks = (dkLen + hLen - 1) ~/ hLen;
  final passBytes = utf8.encode(password);
  final out = BytesBuilder(copy: false);
  for (var block = 1; block <= blocks; block++) {
    final blockBytes = Uint8List(4)
      ..[0] = (block >> 24) & 0xff
      ..[1] = (block >> 16) & 0xff
      ..[2] = (block >> 8) & 0xff
      ..[3] = block & 0xff;
    var u = _hmac(passBytes, [...salt, ...blockBytes]);
    final t = Uint8List.fromList(u);
    for (var i = 1; i < iterations; i++) {
      u = _hmac(passBytes, u);
      for (var j = 0; j < hLen; j++) {
        t[j] ^= u[j];
      }
    }
    out.add(t);
  }
  return Uint8List.fromList(out.toBytes()).sublist(0, dkLen);
}

String hashPassword(String password) {
  final rng = Random.secure();
  final salt = Uint8List.fromList(List.generate(_saltBytes, (_) => rng.nextInt(256)));
  final digest = _pbkdf2(password, salt, _iterations, _dkLen);
  return 'pbkdf2_sha256\$$_iterations\$'
      '${base64Encode(salt)}\$${base64Encode(digest)}';
}

bool verifyPassword(String password, String stored) {
  try {
    final parts = stored.split('\$');
    if (parts.length != 4 || parts[0] != 'pbkdf2_sha256') return false;
    final iterations = int.parse(parts[1]);
    final salt = base64Decode(parts[2]);
    final expected = base64Decode(parts[3]);
    final digest = _pbkdf2(password, salt, iterations, expected.length);
    if (digest.length != expected.length) return false;
    var diff = 0;
    for (var i = 0; i < digest.length; i++) {
      diff |= digest[i] ^ expected[i];
    }
    return diff == 0;
  } catch (_) {
    return false;
  }
}
