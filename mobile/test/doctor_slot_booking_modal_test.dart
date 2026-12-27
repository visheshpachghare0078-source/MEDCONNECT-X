import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:medconnect_mobile/features/appointments/doctor_slot_booking_modal.dart';
import 'package:medconnect_mobile/services/medconnect_api.dart';

class _AvailabilityApi extends MedConnectApi {
  _AvailabilityApi() : super(baseUrl: 'http://localhost/api/v1');

  Map<String, dynamic>? lastQuery;

  @override
  Future<dynamic> get(
    String path, {
    String? token,
    Map<String, dynamic>? query,
    CancelToken? cancelToken,
  }) async {
    lastQuery = query;
    final now = DateTime.now();
    final todaySlot = DateTime(now.year, now.month, now.day, 23, 0).toUtc();
    return [
      {
        'starts_at': todaySlot.toIso8601String(),
        'ends_at': todaySlot.add(const Duration(hours: 1)).toIso8601String(),
      },
    ];
  }
}

String _dayKey(DateTime date) =>
    '${date.year.toString().padLeft(4, '0')}-'
    '${date.month.toString().padLeft(2, '0')}-'
    '${date.day.toString().padLeft(2, '0')}';

void main() {
  testWidgets(
    'fetches today slots even when initialDate is tomorrow',
    (tester) async {
      final api = _AvailabilityApi();
      final now = DateTime.now();
      final today = DateTime(now.year, now.month, now.day);
      final tomorrow = today.add(const Duration(days: 1));

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: DoctorSlotBookingModal(
              api: api,
              token: 'test-token',
              doctorId: 'doc-1',
              doctorName: 'Riddhi',
              specialty: 'Cardiology',
              initialDate: tomorrow,
              durationMinutes: 60,
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(api.lastQuery?['from_date'], _dayKey(today));
      expect(
        api.lastQuery?['to_date'],
        _dayKey(today.add(const Duration(days: 14))),
      );

      // Tap today's card in the carousel and confirm the slot renders.
      await tester.tap(find.text(today.day.toString()).first);
      await tester.pumpAndSettle();
      expect(find.text('11:00 PM'), findsOneWidget);
    },
  );
}
