import 'package:flutter/material.dart';

Future<DateTimeRange?> chooseRescheduleTime(
  BuildContext context, DateTime currentStart, Duration duration,
) async {
  final now = DateTime.now();
  final today = DateTime(now.year, now.month, now.day);
  final candidateDate = DateTime(currentStart.year, currentStart.month, currentStart.day);
  final initialDate = candidateDate.isBefore(today) ? today : candidateDate;
  final date = await showDatePicker(
    context: context,
    initialDate: initialDate,
    firstDate: today,
    lastDate: today.add(const Duration(days: 365)),
  );
  if (date == null || !context.mounted) return null;
  final time = await showTimePicker(context: context, initialTime: TimeOfDay.fromDateTime(currentStart));
  if (time == null) return null;
  final start = DateTime(date.year, date.month, date.day, time.hour, time.minute);
  if (!start.isAfter(DateTime.now())) {
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Choose a future date and time.')),
      );
    }
    return null;
  }
  return DateTimeRange(start: start, end: start.add(duration));
}
