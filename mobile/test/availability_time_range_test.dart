import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:medconnect_mobile/features/doctor/availability_time_range.dart';

void main() {
  test('rejects an end time equal to the start time', () {
    const time = TimeOfDay(hour: 9, minute: 30);

    expect(isValidAvailabilityTimeRange(time, time), isFalse);
  });

  test('rejects an end time earlier than the start time', () {
    expect(
      isValidAvailabilityTimeRange(
        const TimeOfDay(hour: 17, minute: 0),
        const TimeOfDay(hour: 9, minute: 0),
      ),
      isFalse,
    );
  });

  test('accepts an end time later than the start time', () {
    expect(
      isValidAvailabilityTimeRange(
        const TimeOfDay(hour: 9, minute: 30),
        const TimeOfDay(hour: 17, minute: 0),
      ),
      isTrue,
    );
  });
}
