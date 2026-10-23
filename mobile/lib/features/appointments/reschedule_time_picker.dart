import 'package:flutter/material.dart';

Future<DateTimeRange?> chooseRescheduleTime(
  BuildContext context, DateTime currentStart, Duration duration,
) async {
  final date = await showDatePicker(
    context: context,
    initialDate: currentStart.isAfter(DateTime.now()) ? currentStart : DateTime.now().add(const Duration(days: 1)),
    firstDate: DateTime.now(),
    lastDate: DateTime.now().add(const Duration(days: 365)),
  );
  if (date == null || !context.mounted) return null;
  final time = await showTimePicker(context: context, initialTime: TimeOfDay.fromDateTime(currentStart));
  if (time == null) return null;
  final start = DateTime(date.year, date.month, date.day, time.hour, time.minute);
  if (!start.isAfter(DateTime.now())) return null;
  return DateTimeRange(start: start, end: start.add(duration));
}
