import 'package:dio/dio.dart' show CancelToken;
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:medconnect_mobile/features/doctor/availability_screen.dart';
import 'package:medconnect_mobile/services/medconnect_api.dart';

void main() {
  testWidgets('failed load shows retry and hides save controls', (
    tester,
  ) async {
    final api = _FakeAvailabilityApi();
    await tester.pumpWidget(
      MaterialApp(
        home: DoctorAvailabilityScreen(api: api, token: 'synthetic-token'),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Availability could not be loaded'), findsOneWidget);
    expect(find.text('Availability service unavailable.'), findsOneWidget);
    expect(find.text('Retry'), findsOneWidget);
    expect(find.text('Save availability'), findsNothing);
    expect(find.text('Add weekly hours'), findsNothing);

    api.shouldFail = false;
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();

    expect(find.text('No weekly hours set'), findsOneWidget);
    expect(find.text('Save availability'), findsOneWidget);
    expect(find.text('Add weekly hours'), findsOneWidget);
  });
}

class _FakeAvailabilityApi extends MedConnectApi {
  _FakeAvailabilityApi() : super(baseUrl: 'https://test.invalid/api/v1');

  bool shouldFail = true;

  @override
  Future<dynamic> get(
    String path, {
    String? token,
    Map<String, dynamic>? query,
    CancelToken? cancelToken,
  }) async {
    if (shouldFail) {
      throw const ApiException(
        'Availability service unavailable.',
        statusCode: 503,
      );
    }
    return <dynamic>[];
  }
}
