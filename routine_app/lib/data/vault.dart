import 'dart:convert';
import 'dart:typed_data';

import 'package:crypto/crypto.dart' show sha256;
import 'package:pointycastle/export.dart';

import 'auth.dart';

/// Encrypted data file used for export and import (.aubdb). Drive backups use the same key
/// scheme around the whole SQLite file; see BackupEngine.kt.
///
/// All tables are sealed with AES-256-GCM under a random data key. The data key is stored
/// once per active account, wrapped with a key derived from that account's PBKDF2 password
/// digest. Opening the file therefore needs a username and password that exist inside it;
/// the only plaintext is a hashed account id, a salt and an iteration count per account.
const String vaultFormat = 'aub-routine-vault';
const int vaultVersion = 1;

typedef Tables = Map<String, List<Map<String, Object?>>>;

Uint8List newDataKey() => randomBytes(32);

Uint8List _wrapKey(List<int> digest) => Uint8List.fromList(
    sha256.convert(<int>[...utf8.encode('aub-routine-wrap'), ...digest]).bytes);

String _keyId(String username) =>
    sha256.convert(utf8.encode(username.trim().toLowerCase())).toString().substring(0, 24);

Uint8List _gcm(bool encrypt, Uint8List key, Uint8List nonce, Uint8List input) {
  final cipher = GCMBlockCipher(AESEngine())
    ..init(encrypt, AEADParameters(KeyParameter(key), 128, nonce, Uint8List(0)));
  return cipher.process(input);
}

String _seal(Uint8List key, List<int> plain) {
  final nonce = randomBytes(12);
  return base64Encode(<int>[...nonce, ..._gcm(true, key, nonce, Uint8List.fromList(plain))]);
}

/// Throws [InvalidCipherTextException] when the key is wrong or the data was altered.
Uint8List _open(Uint8List key, String sealed) {
  final bytes = base64Decode(sealed);
  if (bytes.length < 28) throw const FormatException('The data file is damaged.');
  return _gcm(false, key, bytes.sublist(0, 12), bytes.sublist(12));
}

/// [tables] must include `users`; every active account gets a key slot.
String sealVault(Tables tables, String updatedAt, Uint8List dataKey) {
  final slots = <String, Object?>{};
  for (final user in tables['users'] ?? const <Map<String, Object?>>[]) {
    if (user['active'] != 1) continue;
    final (iterations, salt, digest) = parseHash(user['password_hash'] as String);
    slots[_keyId(user['username'] as String)] = <String, Object?>{
      'i': iterations,
      's': base64Encode(salt),
      'k': _seal(_wrapKey(digest), dataKey),
    };
  }
  final payload = jsonEncode(<String, Object?>{'updated_at': updatedAt, 'tables': tables});
  return jsonEncode(<String, Object?>{
    'format': vaultFormat,
    'version': vaultVersion,
    'keys': slots,
    'data': _seal(dataKey, utf8.encode(payload)),
  });
}

class VaultContents {
  const VaultContents(this.tables, this.updatedAt, this.dataKey);

  final Tables tables;
  final String updatedAt;
  final Uint8List dataKey;
}

Map<String, Object?> _header(String text) {
  final Object? header;
  try {
    header = jsonDecode(text);
  } on FormatException {
    throw const FormatException('This is not an AUB Routine data file.');
  }
  if (header is! Map || header['format'] != vaultFormat) {
    throw const FormatException('This is not an AUB Routine data file.');
  }
  if (header['version'] != vaultVersion) {
    throw const FormatException('This data file needs a newer version of the app.');
  }
  return header.cast<String, Object?>();
}

VaultContents _decode(String text, Uint8List dataKey) {
  final payload = jsonDecode(utf8.decode(_open(dataKey, _header(text)['data'] as String)));
  final tables = <String, List<Map<String, Object?>>>{
    for (final entry in (payload['tables'] as Map).entries)
      entry.key as String: <Map<String, Object?>>[
        for (final row in entry.value as List) (row as Map).cast<String, Object?>(),
      ],
  };
  return VaultContents(tables, payload['updated_at'] as String? ?? '', dataKey);
}

/// Opens a file with the data key already stored on this device.
/// Throws [InvalidCipherTextException] if the file was sealed with a different key.
VaultContents openVault(String text, Uint8List dataKey) => _decode(text, dataKey);

/// The iteration count and salt of an account's key slot, or null if it has none.
/// Throws [FormatException] for a file that is not a valid data file.
(int, Uint8List)? vaultSlot(String text, String username) {
  final slot = (_header(text)['keys'] as Map?)?[_keyId(username)];
  if (slot is! Map) return null;
  final iterations = slot['i'];
  // A crafted file must not be able to stall the phone with a huge iteration count.
  if (iterations is! int || iterations < 10000 || iterations > 5000000) {
    throw const FormatException('The data file is damaged.');
  }
  return (iterations, base64Decode(slot['s'] as String));
}

/// Opens a file with the PBKDF2 digest of an account's password (see [vaultSlot]).
/// Returns null when the password was wrong.
VaultContents? unlockVaultWithDigest(String text, String username, List<int> digest) {
  final slot = (_header(text)['keys'] as Map)[_keyId(username)] as Map;
  try {
    return _decode(text, _open(_wrapKey(digest), slot['k'] as String));
  } on InvalidCipherTextException {
    return null;
  } on ArgumentError {
    return null;
  }
}

/// Opens a file with an account's credentials. Returns null when the sign-in is wrong.
VaultContents? unlockVault(String text, String username, String password) {
  final slot = vaultSlot(text, username);
  if (slot == null) return null;
  return unlockVaultWithDigest(text, username, pbkdf2(password, slot.$2, slot.$1, 32));
}
