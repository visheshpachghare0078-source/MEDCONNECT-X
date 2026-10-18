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
            baseUrl: '${(baseUrl ?? _defaultBaseUrl).replaceAll(RegExp(r'/+$'), '')}/',
            connectTimeout: const Duration(seconds: 10),
            receiveTimeout: const Duration(seconds: 20),
            headers: const {'Accept': 'application/json'},
          ),
        );

  static const _defaultBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8000/api/v1',
  );

  final Dio _dio;

  Future<dynamic> get(
    String path, {
    String? token,
    Map<String, dynamic>? query,
  }) =>
      _send('GET', path, token: token, query: query);

  Future<dynamic> post(
    String path, {
    String? token,
    Object? body,
  }) =>
      _send('POST', path, token: token, body: body);

  Future<dynamic> patch(
    String path, {
    String? token,
    Object? body,
  }) =>
      _send('PATCH', path, token: token, body: body);

  Future<dynamic> put(
    String path, {
    String? token,
    Object? body,
  }) =>
      _send('PUT', path, token: token, body: body);

  Future<dynamic> delete(String path, {String? token, Object? body}) =>
      _send('DELETE', path, token: token, body: body);

  Future<dynamic> _send(
    String method,
    String path, {
    String? token,
    Object? body,
    Map<String, dynamic>? query,
  }) async {
    try {
      final response = await _dio.request<dynamic>(
        path,
        data: body,
        queryParameters: query,
        options: Options(
          method: method,
          headers: token == null ? null : {'Authorization': 'Bearer $token'},
        ),
      );
      return response.data;
    } on DioException catch (error) {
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
