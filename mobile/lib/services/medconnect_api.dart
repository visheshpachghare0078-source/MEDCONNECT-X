import 'dart:io';

import 'package:dio/dio.dart';

class ApiException implements Exception {
  const ApiException(this.message, {this.statusCode});

  final String message;
  final int? statusCode;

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
        ),
      );

  static const _defaultBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'https://medconnect-x-staging-api.onrender.com/api/v1',
  );

  final Dio _dio;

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
        ),
      );
      return response.data;
    } on DioException catch (error) {
      if (CancelToken.isCancel(error)) rethrow;
      final data = error.response?.data;
      final detail = data is Map<String, dynamic> ? data['detail'] : null;
      final message = detail is String
          ? detail
          : error.response == null
          ? 'Could not reach the MEDCONNECT X API. Check the server and API address.'
          : 'The request could not be completed.';
      throw ApiException(message, statusCode: error.response?.statusCode);
    }
  }
}
