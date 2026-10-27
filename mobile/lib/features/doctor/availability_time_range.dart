import 'package:flutter/material.dart';

bool isValidAvailabilityTimeRange(TimeOfDay start, TimeOfDay end) {
  final startMinutes = start.hour * 60 + start.minute;
  final endMinutes = end.hour * 60 + end.minute;
  return endMinutes > startMinutes;
}
