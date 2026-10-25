import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:medconnect_mobile/services/medconnect_api.dart';

void main() {
  test('validation errors omit submitted values and retain useful messages', () async {
    final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    final requestSubscription = server.listen((request) async {
      request.response.statusCode = HttpStatus.unprocessableEntity;
      request.response.headers.contentType = ContentType.json;
      request.response.write(jsonEncode({
        'detail': [
          {
            'loc': ['body', 'email'],
            'msg': 'Invalid email address',
            'input': 'private-patient-value',
          },
        ],
      }));
      await request.response.close();
    });
    addTearDown(() async {
      await requestSubscription.cancel();
      await server.close(force: true);
    });

    final api = MedConnectApi(baseUrl: 'http://127.0.0.1:${server.port}/api/v1');
    try {
      await api.get('test');
      fail('Expected an API exception.');
    } on ApiException catch (error) {
      expect(error.statusCode, HttpStatus.unprocessableEntity);
      expect(error.message, contains('email: Invalid email address'));
      expect(error.message, isNot(contains('private-patient-value')));
    }
  });
}
