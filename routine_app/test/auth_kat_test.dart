import 'package:flutter_test/flutter_test.dart';
import 'package:aub_routine/data/auth.dart';

void main() {
  test('pbkdf2 format and roundtrip', () {
    final h = hashPassword('TestPass123');
    expect(h.startsWith('pbkdf2_sha256\$600000\$'), isTrue);
    expect(verifyPassword('TestPass123', h), isTrue);
    expect(verifyPassword('wrong', h), isFalse);
  });
}
