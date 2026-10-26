import 'package:dio/dio.dart' show CancelToken;
import 'package:flutter/material.dart';

import 'package:medconnect_mobile/features/patient/patient_dashboard.dart';
import 'package:medconnect_mobile/services/medconnect_api.dart';
import 'package:medconnect_mobile/theme/medconnect_design_system.dart';
import 'package:medconnect_mobile/widgets/glass_components.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const _ProfileHarness());
}

class _ProfileHarness extends StatelessWidget {
  const _ProfileHarness();

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'MEDCONNECT X UI preview',
    theme: buildMedConnectTheme(brightness: Brightness.light),
    darkTheme: buildMedConnectTheme(brightness: Brightness.dark),
    builder: (context, child) =>
        WellnessBackdrop(child: child ?? const SizedBox.shrink()),
    home: PatientDashboard(
      api: _SyntheticApi(),
      token: 'synthetic-preview-token',
      user: const {
        'id': 'synthetic-patient-id',
        'full_name': 'Synthetic Patient',
        'role': 'patient',
      },
      onSignOut: () {},
      onPreferencesChanged: (_) {},
    ),
    showPerformanceOverlay: true,
  );
}

class _SyntheticApi extends MedConnectApi {
  _SyntheticApi() : super(baseUrl: 'https://test.invalid/api/v1');

  final _startsAt = DateTime.now().add(const Duration(days: 1)).toUtc();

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
          'bio': 'Synthetic profile for local visual checks.',
          'average_rating': 4.8,
          'review_count': 12,
        },
      ];
    }
    if (path == 'connections') {
      return [
        {
          'id': 'synthetic-connection-id',
          'patient_id': 'synthetic-patient-id',
          'doctor_id': 'synthetic-doctor-id',
          'status': 'accepted',
          'requested_at': _startsAt.toIso8601String(),
          'responded_at': _startsAt.toIso8601String(),
          'doctor_name': 'Dr. Demo Cardiologist',
          'patient_name': 'Synthetic Patient',
          'specialty': 'Cardiology',
        },
      ];
    }
    if (path == 'appointments') {
      return [
        {
          'id': 'synthetic-appointment-id',
          'status': 'confirmed',
          'starts_at': _startsAt.toIso8601String(),
          'ends_at': _startsAt
              .add(const Duration(minutes: 60))
              .toIso8601String(),
          'created_at': DateTime.now().toUtc().toIso8601String(),
          'doctor_id': 'synthetic-doctor-id',
          'patient_id': 'synthetic-patient-id',
          'connection_id': 'synthetic-connection-id',
          'doctor_name': 'Dr. Demo Cardiologist',
          'patient_name': 'Synthetic Patient',
          'specialty': 'Cardiology',
        },
      ];
    }
    if (path.startsWith('doctors/') && path.endsWith('/availability')) {
      final date = query!['from_date'] as String;
      return [
        {'starts_at': DateTime.parse('${date}T10:00:00Z').toIso8601String()},
      ];
    }
    return <dynamic>[];
  }

  @override
  Future<dynamic> post(String path, {String? token, Object? body}) async =>
      <String, dynamic>{};
}
