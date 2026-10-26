import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:medconnect_mobile/services/medconnect_api.dart';

void main() {
  for (final sample in [
    (status: HttpStatus.badRequest, body: {'detail': 'Invalid request.'}),
    (
      status: HttpStatus.unauthorized,
      body: {'detail': 'Please sign in again.'},
    ),
    (status: HttpStatus.notFound, body: {'detail': 'Doctor not found.'}),
    (
      status: HttpStatus.internalServerError,
      body: {'detail': 'Service error.'},
    ),
  ]) {
    test('HTTP ${sample.status} returns its server message', () async {
      final error = await _getApiException(
        status: sample.status,
        body: jsonEncode(sample.body),
      );
      expect(error.statusCode, sample.status);
      expect(error.message, sample.body['detail']);
    });
  }

  test('422 validation errors omit submitted values', () async {
    final error = await _getApiException(
      status: HttpStatus.unprocessableEntity,
      body: jsonEncode({
        'detail': [
          {
            'loc': ['body', 'email'],
            'msg': 'Invalid email address',
            'input': 'private-patient-value',
          },
        ],
      }),
    );
    expect(error.statusCode, HttpStatus.unprocessableEntity);
    expect(error.message, contains('email: Invalid email address'));
    expect(error.message, isNot(contains('private-patient-value')));
  });

  test('malformed JSON uses a safe HTTP status message', () async {
    final error = await _getApiException(
      status: HttpStatus.internalServerError,
      body: '{"detail":',
    );
    expect(error.statusCode, HttpStatus.internalServerError);
    expect(error.message, contains('HTTP 500'));
    expect(error.message, isNot(contains('{"detail":')));
  });

  test('network failures return a clear connection message', () async {
    final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    final port = server.port;
    await server.close(force: true);
    final api = MedConnectApi(baseUrl: 'http://127.0.0.1:$port/api/v1');

    try {
      await api.get('test');
      fail('Expected an API exception.');
    } on ApiException catch (error) {
      expect(error.statusCode, isNull);
      expect(error.message, contains('Could not reach the MEDCONNECT X API'));
    }
  });
}

Future<ApiException> _getApiException({
  required int status,
  required String body,
}) async {
  final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
  final requestSubscription = server.listen((request) async {
    request.response.statusCode = status;
    request.response.headers.contentType = ContentType.json;
    request.response.write(body);
    await request.response.close();
  });
  try {
    final api = MedConnectApi(
      baseUrl: 'http://127.0.0.1:${server.port}/api/v1',
    );
    await api.get('test');
    throw StateError('Expected an API exception.');
  } on ApiException catch (error) {
    return error;
  } finally {
    await requestSubscription.cancel();
    await server.close(force: true);
  }
}
