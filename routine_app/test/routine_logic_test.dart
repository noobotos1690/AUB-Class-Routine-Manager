import 'package:aub_routine/data/models.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('time handling', () {
    test('minutesOf converts 24h times', () {
      expect(minutesOf('08:00'), 480);
      expect(minutesOf('18:20'), 1100);
      expect(minutesOf('13:30'), 810);
    });

    test('formatTime switches to 12h with padded minutes', () {
      expect(formatTime('08:00'), '08:00 AM');
      expect(formatTime('13:30'), '01:30 PM');
      expect(formatTime('12:00'), '12:00 PM');
      expect(formatTime('00:15'), '12:15 AM');
      expect(formatTime('nonsense'), 'nonsense');
    });

    test('overlaps is strict about touching edges', () {
      expect(overlaps('08:00', '09:30', '09:00', '10:00'), isTrue);
      expect(overlaps('08:00', '09:30', '09:30', '11:00'), isFalse);
      expect(overlaps('08:00', '09:30', '07:00', '08:00'), isFalse);
      expect(overlaps('08:00', '09:30', '08:00', '09:30'), isTrue);
    });
  });

  group('dates', () {
    test('formatDate renders a readable day', () {
      expect(formatDate('2026-11-15'), '15 Nov 2026');
    });

    test('weekdayOf maps the academic week', () {
      expect(weekdayOf('2026-11-15'), 'Sun');
      expect(weekdayOf('2026-11-16'), 'Mon');
      expect(weekdayOf('2026-11-19'), 'Thu');
    });

    test('every configured slot is 90 minutes and ordered', () {
      for (var index = 0; index < timeSlots.length; index++) {
        final (start, end) = timeSlots[index];
        expect(minutesOf(end) - minutesOf(start), 90);
        if (index > 0) {
          expect(minutesOf(start), greaterThan(minutesOf(timeSlots[index - 1].$2)));
        }
      }
    });
  });

  group('constants', () {
    test('the academic week is Sunday through Friday with sections A and B', () {
      expect(days, <String>['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']);
      expect(sections, <String>['A', 'B']);
      expect(testTypes, contains('Midterm'));
    });
  });
}
