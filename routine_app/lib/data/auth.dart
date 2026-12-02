import 'dart:convert';
import 'dart:math';
import 'dart:typed_data';

import 'package:pointycastle/export.dart';

/// PBKDF2-HMAC-SHA256, 600k iterations, stored as
/// `pbkdf2_sha256$600000$<b64salt>$<b64hash>`.
const int hashIterations = 600000;

/// Pure-Dart PBKDF2 for tests and tools. The app derives on the Android side instead,
/// because this takes about 25 seconds per password on a phone.
Uint8List pbkdf2(String password, List<int> salt, int iterations, int length) {
  final kdf = PBKDF2KeyDerivator(HMac(SHA256Digest(), 64))
    ..init(Pbkdf2Parameters(Uint8List.fromList(salt), iterations, length));
  return kdf.process(Uint8List.fromList(utf8.encode(password)));
}

Uint8List randomBytes(int length) {
  final rng = Random.secure();
  return Uint8List.fromList(List<int>.generate(length, (_) => rng.nextInt(256)));
}

/// Splits a stored hash into its iteration count, salt and digest.
(int, Uint8List, Uint8List) parseHash(String stored) {
  final parts = stored.split('\$');
  if (parts.length != 4 || parts[0] != 'pbkdf2_sha256') {
    throw const FormatException('Unknown password hash format.');
  }
  return (int.parse(parts[1]), base64Decode(parts[2]), base64Decode(parts[3]));
}

String formatHash(int iterations, List<int> salt, List<int> digest) =>
    'pbkdf2_sha256\$$iterations\$${base64Encode(salt)}\$${base64Encode(digest)}';

String hashPassword(String password) {
  final salt = randomBytes(16);
  return formatHash(hashIterations, salt, pbkdf2(password, salt, hashIterations, 32));
}

/// Constant-time comparison of a freshly derived digest with a stored hash.
bool digestMatches(String stored, List<int> digest) {
  final (_, _, expected) = parseHash(stored);
  if (digest.length != expected.length) return false;
  var diff = 0;
  for (var i = 0; i < digest.length; i++) {
    diff |= digest[i] ^ expected[i];
  }
  return diff == 0;
}

bool verifyPassword(String password, String stored) {
  try {
    final (iterations, salt, expected) = parseHash(stored);
    return digestMatches(stored, pbkdf2(password, salt, iterations, expected.length));
  } catch (_) {
    return false;
  }
}
