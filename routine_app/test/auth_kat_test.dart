import 'dart:convert';

import 'package:aub_routine/data/auth.dart';
import 'package:aub_routine/data/vault.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:pointycastle/export.dart' show InvalidCipherTextException;

void main() {
  test('pbkdf2 matches the RFC 7914 test vector', () {
    final digest = pbkdf2('passwd', utf8.encode('salt'), 1, 64);
    expect(
      digest.map((b) => b.toRadixString(16).padLeft(2, '0')).join(),
      '55ac046e56e3089fec1691c22544b605f94185216dde0465e68b9d57c20dacbc'
      '49ca9cccf179b645991664b39d77ef317c71b845b1e30bd509112041d3a19783',
    );
  });

  test('password hash format and roundtrip', () {
    final hash = hashPassword('TestPass123');
    expect(hash.startsWith('pbkdf2_sha256\$600000\$'), isTrue);
    expect(verifyPassword('TestPass123', hash), isTrue);
    expect(verifyPassword('wrong', hash), isFalse);
  });

  group('vault', () {
    final hash = hashPassword('Admin12345');
    final tables = <String, List<Map<String, Object?>>>{
      'users': [
        {'user_id': 'U-001', 'username': 'admin', 'password_hash': hash, 'active': 1},
        {'user_id': 'U-002', 'username': 'gone', 'password_hash': hash, 'active': 0},
      ],
      'rooms': [
        {'room_id': 'R-001', 'room_code': 'C-201', 'capacity': 45},
      ],
    };
    final key = newDataKey();
    final sealed = sealVault(tables, '2026-12-02T00:00:00Z', key);

    test('hides the data', () {
      expect(sealed.contains('C-201'), isFalse);
      expect(sealed.contains('admin'), isFalse);
      expect(sealed.contains('pbkdf2'), isFalse);
    });

    test('opens with an account and with the stored key', () {
      final unlocked = unlockVault(sealed, 'Admin', 'Admin12345')!;
      expect(unlocked.tables['rooms']!.single['room_code'], 'C-201');
      expect(unlocked.updatedAt, '2026-12-02T00:00:00Z');
      expect(unlocked.dataKey, key);
      expect(openVault(sealed, key).tables['users']!.length, 2);
    });

    test('rejects wrong passwords, inactive accounts and other keys', () {
      expect(unlockVault(sealed, 'admin', 'nope'), isNull);
      expect(unlockVault(sealed, 'gone', 'Admin12345'), isNull);
      expect(unlockVault(sealed, 'nobody', 'Admin12345'), isNull);
      expect(() => openVault(sealed, newDataKey()), throwsA(isA<InvalidCipherTextException>()));
      expect(() => openVault('{"hello":1}', key), throwsFormatException);
    });
  });
}
