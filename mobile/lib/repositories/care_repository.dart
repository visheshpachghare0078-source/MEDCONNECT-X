import 'package:dio/dio.dart';

import '../models/care_models.dart';
import '../services/medconnect_api.dart';

/// Typed read operations used by patient and doctor care dashboards.
class CareRepository {
  const CareRepository(this._api, this._token);

  final MedConnectApi _api;
  final String _token;

  Future<List<DoctorDirectoryEntry>> listDoctors({
    String? nameQuery,
    String? region,
    int limit = 25,
    String? afterDoctorId,
    int? availableWeekday,
    String? availableAt,
    CancelToken? cancelToken,
  }) async => _readList(
    'doctors',
    parser: DoctorDirectoryEntry.fromJson,
    query: {
      'limit': limit,
      ..._optionalParameter(
        'query',
        nameQuery?.trim().isNotEmpty == true ? nameQuery!.trim() : null,
      ),
      ..._optionalParameter(
        'region',
        region?.trim().isNotEmpty == true ? region!.trim() : null,
      ),
      ..._optionalParameter('after_doctor_id', afterDoctorId),
      ..._optionalParameter('available_weekday', availableWeekday),
      ..._optionalParameter('available_at', availableAt),
    },
    cancelToken: cancelToken,
  );

  Future<List<CareConnection>> listOutgoingRequests({
    int limit = 50,
    String? beforeRequestedAt,
    String? beforeConnectionId,
  }) => _readList(
    'connections/requests/outgoing',
    parser: CareConnection.fromJson,
    query: {
      'limit': limit,
      ..._optionalParameter('before_requested_at', beforeRequestedAt),
      ..._optionalParameter('before_connection_id', beforeConnectionId),
    },
  );

  Future<List<CareConnection>> listIncomingRequests({
    int limit = 50,
    String? afterRequestedAt,
    String? afterConnectionId,
  }) => _readList(
    'connections/requests/incoming',
    parser: CareConnection.fromJson,
    query: {
      'limit': limit,
      ..._optionalParameter('after_requested_at', afterRequestedAt),
      ..._optionalParameter('after_connection_id', afterConnectionId),
    },
  );

  Future<List<CareConnection>> listConnections({
    int limit = 50,
    String? beforeRequestedAt,
    String? beforeConnectionId,
  }) => _readList(
    'connections',
    parser: CareConnection.fromJson,
    query: {
      'limit': limit,
      ..._optionalParameter('before_requested_at', beforeRequestedAt),
      ..._optionalParameter('before_connection_id', beforeConnectionId),
    },
  );

  Future<List<AppointmentSummary>> listAppointments({
    int limit = 50,
    String? afterStartsAt,
    String? afterCreatedAt,
    String? afterAppointmentId,
  }) => _readList(
    'appointments',
    parser: AppointmentSummary.fromJson,
    query: {
      'limit': limit,
      ..._optionalParameter('after_starts_at', afterStartsAt),
      ..._optionalParameter('after_created_at', afterCreatedAt),
      ..._optionalParameter('after_appointment_id', afterAppointmentId),
    },
  );

  Future<List<T>> _readList<T>(
    String path, {
    required T Function(Map<String, dynamic>) parser,
    required Map<String, dynamic> query,
    CancelToken? cancelToken,
  }) async {
    final result = await _api.get(
      path,
      token: _token,
      query: query,
      cancelToken: cancelToken,
    );
    return (result as List)
        .map((item) => parser(Map<String, dynamic>.from(item as Map)))
        .toList(growable: false);
  }
}

Map<String, dynamic> _optionalParameter(String key, Object? value) =>
    value == null ? const {} : {key: value};
