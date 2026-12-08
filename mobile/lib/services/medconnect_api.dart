import 'dart:convert';
import 'dart:io';

import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';

class ApiException implements Exception {
  const ApiException(this.message, {this.statusCode, this.retryAfter});

  final String message;
  final int? statusCode;
  final Duration? retryAfter;

  @override
  String toString() => message;
}

class MedConnectApi {
  MedConnectApi({String? baseUrl})
    : _dio = Dio(
        BaseOptions(
          baseUrl:
              '${(baseUrl ?? _defaultBaseUrl).replaceAll(RegExp(r'/+$'), '')}/',
          connectTimeout: const Duration(seconds: 45),
          receiveTimeout: const Duration(seconds: 45),
          headers: const {'Accept': 'application/json'},
          responseType: ResponseType.plain,
        ),
      );

  static const _configuredBaseUrl = String.fromEnvironment('API_BASE_URL');

  static String get _defaultBaseUrl {
    if (_configuredBaseUrl.isNotEmpty) return _configuredBaseUrl;

    if (kDebugMode) {
      return switch (defaultTargetPlatform) {
        TargetPlatform.android => 'http://10.0.2.2:8000/api/v1',
        TargetPlatform.iOS => 'http://127.0.0.1:8000/api/v1',
        _ => 'http://localhost:8000/api/v1',
      };
    }

    return 'https://medconnect-x-staging-api.onrender.com/api/v1';
  }

  final Dio _dio;

  String get baseUrl => _dio.options.baseUrl;

  void setBaseUrl(String newUrl) {
    _dio.options.baseUrl = '${newUrl.replaceAll(RegExp(r'/+$'), '')}/';
  }

  Future<WebSocket> connectChatRealtime({
    required String connectionId,
    required String token,
  }) async {
    final base = Uri.parse(_dio.options.baseUrl);
    final websocketBase = base.replace(
      scheme: base.scheme == 'https' ? 'wss' : 'ws',
    );
    final uri = websocketBase.resolve(
      'connections/${Uri.encodeComponent(connectionId)}/messages/realtime',
    );
    final socket = await WebSocket.connect(
      uri.toString(),
      headers: {'Authorization': 'Bearer $token'},
    );
    socket.pingInterval = const Duration(seconds: 20);
    return socket;
  }

  Future<dynamic> get(
    String path, {
    String? token,
    Map<String, dynamic>? query,
    CancelToken? cancelToken,
  }) =>
      _send('GET', path, token: token, query: query, cancelToken: cancelToken);

  Future<dynamic> post(String path, {String? token, Object? body}) =>
      _send('POST', path, token: token, body: body);

  Future<dynamic> uploadMedicalDocument({
    required String medicalRecordId,
    required String token,
    required List<int> bytes,
    required String filename,
    required String contentType,
  }) {
    final form = FormData.fromMap({
      'file': MultipartFile.fromBytes(
        bytes,
        filename: filename,
        contentType: DioMediaType.parse(contentType),
      ),
    });
    return _send(
      'POST',
      'medical-records/${Uri.encodeComponent(medicalRecordId)}/documents',
      token: token,
      body: form,
      sendTimeout: const Duration(minutes: 6),
      receiveTimeout: const Duration(minutes: 2),
      networkFailureMessage:
          'The upload could not finish. Check your connection and try again. '
          'If the file is large, try a smaller copy.',
    );
  }

  Future<dynamic> postMultipart({
    required String path,
    required String token,
    required List<int> bytes,
    required String filename,
    required String contentType,
    Map<String, String>? fields,
  }) {
    final form = FormData.fromMap({
      ...?fields,
      'file': MultipartFile.fromBytes(
        bytes,
        filename: filename,
        contentType: DioMediaType.parse(contentType),
      ),
    });
    return _send(
      'POST',
      path,
      token: token,
      body: form,
      sendTimeout: const Duration(minutes: 6),
      receiveTimeout: const Duration(minutes: 2),
      networkFailureMessage:
          'The upload could not finish. Check your connection and try again.',
    );
  }

  Future<dynamic> patch(String path, {String? token, Object? body}) =>
      _send('PATCH', path, token: token, body: body);

  Future<dynamic> put(String path, {String? token, Object? body}) =>
      _send('PUT', path, token: token, body: body);

  Future<dynamic> delete(String path, {String? token, Object? body}) =>
      _send('DELETE', path, token: token, body: body);

  Future<dynamic> _send(
    String method,
    String path, {
    String? token,
    Object? body,
    Map<String, dynamic>? query,
    CancelToken? cancelToken,
    Duration? sendTimeout,
    Duration? receiveTimeout,
    String? networkFailureMessage,
  }) async {
    try {
      final response = await _dio.request<dynamic>(
        path,
        data: body,
        queryParameters: query,
        cancelToken: cancelToken,
        options: Options(
          method: method,
          headers: token == null ? null : {'Authorization': 'Bearer $token'},
          sendTimeout: sendTimeout ?? _dio.options.sendTimeout,
          receiveTimeout: receiveTimeout ?? _dio.options.receiveTimeout,
        ),
      );
      return _parseResponseData(response.data);
    } on DioException catch (error) {
      if (CancelToken.isCancel(error)) rethrow;
      final response = error.response;
      final message = response == null && networkFailureMessage != null
          ? networkFailureMessage
          : _errorMessage(
              _parseResponseData(response?.data),
              response?.statusCode,
            );
      final retryAfterSeconds = int.tryParse(
        error.response?.headers.value('retry-after') ?? '',
      );
      throw ApiException(
        message,
        statusCode: error.response?.statusCode,
        retryAfter: retryAfterSeconds == null
            ? null
            : Duration(seconds: retryAfterSeconds),
      );
    }
  }

  dynamic _parseResponseData(dynamic data) {
    if (data is! String || data.trim().isEmpty) return data;
    try {
      return jsonDecode(data);
    } on FormatException {
      return data;
    }
  }

  String _errorMessage(dynamic data, int? statusCode) {
    if (data is Map) {
      final detail = data['detail'];
      if (detail is String && detail.trim().isNotEmpty) return detail;

      // FastAPI validation responses use a list of objects. Keep only the
      // location and message fields so user-entered values are never echoed
      // back from the response's `input` field.
      if (detail is List) {
        final issues = detail
            .whereType<Map>()
            .map((issue) {
              final message = issue['msg'];
              final location = issue['loc'];
              final field = location is List && location.isNotEmpty
                  ? location.last.toString()
                  : null;
              if (message is! String || message.trim().isEmpty) return null;
              return field == null ? message : '$field: $message';
            })
            .whereType<String>()
            .toList(growable: false);
        if (issues.isNotEmpty) return issues.join('\n');
      }
    }

    if (statusCode == null) {
      return 'Could not reach the MEDCONNECT X API. Check the server and API address.';
    }
    return 'The request failed (HTTP $statusCode). Please try again. If it continues, contact support with this status code.';
  }
}
