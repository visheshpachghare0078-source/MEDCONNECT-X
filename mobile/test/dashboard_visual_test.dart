import 'package:dio/dio.dart' show CancelToken;
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:medconnect_mobile/features/patient/patient_dashboard.dart';
import 'package:medconnect_mobile/features/patient/lab_report_ocr_modal.dart';
import 'package:medconnect_mobile/features/patient/vitals_tracker_card.dart';
import 'package:medconnect_mobile/services/medconnect_api.dart';
import 'package:medconnect_mobile/theme/medconnect_design_system.dart';
import 'package:medconnect_mobile/widgets/shared_widgets.dart';

void main() {
  testWidgets('discovery cards render synthetic doctors with glass theme', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(360, 780);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 1.2;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    final api = _SyntheticPatientApi();
    await tester.pumpWidget(_dashboard(api));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
      find.text('Dr. Demo Cardiologist'),
      260,
      scrollable: find
          .descendant(
            of: find.byType(RefreshIndicator),
            matching: find.byType(Scrollable),
          )
          .first,
    );

    expect(find.text('Verified doctors'), findsOneWidget);
    expect(find.text('Dr. Demo Cardiologist'), findsOneWidget);
    expect(find.text('Cardiology'), findsWidgets);
    final layoutException = tester.takeException();
    expect(layoutException, isNull, reason: '$layoutException');
  });

  testWidgets(
    'synthetic appointment booking remains reachable and responsive',
    (tester) async {
      final api = _SyntheticPatientApi(includeConnection: true);
      await tester.pumpWidget(_dashboard(api));
      await tester.pumpAndSettle();

      await tester.tap(find.text('Connected').last);
      await tester.pumpAndSettle();
      await tester.tap(find.byTooltip('Request appointment'));
      await tester.pumpAndSettle();

      expect(find.text('Dr. Demo Cardiologist'), findsWidgets);
      expect(find.text('60 min visit'), findsOneWidget);
      await tester.tap(find.text('Select').first);
      await tester.pumpAndSettle();
      expect(find.text('Confirm appointment'), findsOneWidget);
      await tester.tap(find.text('Request appointment'));
      await tester.pumpAndSettle();

      expect(api.postedPaths, contains('appointments'));
      expect(find.text('Appointment request sent.'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('vitals card fits a narrow screen at large text size', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(320, 720);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 1.5;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMedConnectTheme(brightness: Brightness.light),
        home: Scaffold(
          body: VitalsTrackerCard(
            api: _SyntheticPatientApi(),
            token: 'synthetic-token',
            patientId: 'synthetic-patient-id',
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Physiological Vitals'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('records screen fits a narrow screen at large text size', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(320, 720);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 1.5;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMedConnectTheme(brightness: Brightness.light),
        home: const Scaffold(body: RecordsHero()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Everything important,\nin one place.'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('lab report dialog fits a narrow screen at large text size', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(320, 720);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 1.5;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMedConnectTheme(brightness: Brightness.light),
        home: Scaffold(
          body: LabReportOcrModal(
            api: _SyntheticPatientApi(),
            token: 'synthetic-token',
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('AI Lab Report OCR Scanner'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}

Widget _dashboard(_SyntheticPatientApi api, {int initialTab = 0}) =>
    MaterialApp(
      theme: buildMedConnectTheme(brightness: Brightness.light),
      home: PatientDashboard(
        api: api,
        token: 'synthetic-token',
        user: const {
          'id': 'synthetic-patient-id',
          'full_name': 'Synthetic Patient',
          'role': 'patient',
        },
        initialTab: initialTab,
        onSignOut: () {},
        onPreferencesChanged: (_) {},
      ),
    );

class _SyntheticPatientApi extends MedConnectApi {
  _SyntheticPatientApi({this.includeConnection = false})
    : super(baseUrl: 'https://test.invalid/api/v1');

  final bool includeConnection;
  final postedPaths = <String>[];

  @override
  Future<dynamic> get(
    String path, {
    String? token,
    Map<String, dynamic>? query,
    CancelToken? cancelToken,
  }) async {
    if (path == 'doctors') {
      return [
        {
          'doctor_id': 'synthetic-doctor-id',
          'name': 'Dr. Demo Cardiologist',
          'specialty': 'Cardiology',
          'bio': 'Synthetic profile for visual testing.',
          'average_rating': null,
          'review_count': 0,
        },
      ];
    }
    if (path == 'connections' && includeConnection) {
      return [
        {
          'id': 'synthetic-connection-id',
          'patient_id': 'synthetic-patient-id',
          'doctor_id': 'synthetic-doctor-id',
          'status': 'accepted',
          'requested_at': '2026-10-01T10:00:00Z',
          'responded_at': null,
          'doctor_name': 'Dr. Demo Cardiologist',
          'patient_name': 'Synthetic Patient',
          'specialty': 'Cardiology',
        },
      ];
    }
    if (path.startsWith('doctors/') && path.endsWith('/availability')) {
      final fromDate = DateTime.parse(query!['from_date'] as String);
      final start = DateTime(
        fromDate.year,
        fromDate.month,
        fromDate.day + 1,
        10,
      ).toUtc();
      return [
        {'starts_at': start.toIso8601String()},
      ];
    }
    return <dynamic>[];
  }

  @override
  Future<dynamic> post(String path, {String? token, Object? body}) async {
    postedPaths.add(path);
    return <String, dynamic>{};
  }
}
