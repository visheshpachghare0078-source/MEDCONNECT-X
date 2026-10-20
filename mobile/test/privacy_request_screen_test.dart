import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:medconnect_mobile/features/privacy/privacy_request_screen.dart';
import 'package:medconnect_mobile/services/medconnect_api.dart';

class _PrivacyApi extends MedConnectApi {
  _PrivacyApi() : super(baseUrl: 'http://localhost/api/v1');

  final requests = <Map<String, dynamic>>[];
  Map<String, dynamic>? lastBody;

  @override
  Future<dynamic> get(
    String path, {
    String? token,
    Map<String, dynamic>? query,
    CancelToken? cancelToken,
  }) async {
    expect(path, 'privacy/requests');
    return requests;
  }

  @override
  Future<dynamic> post(String path, {String? token, Object? body}) async {
    expect(path, 'privacy/requests');
    lastBody = Map<String, dynamic>.from(body! as Map);
    final now = DateTime.now().toUtc().toIso8601String();
    final request = {
      'id': 'request-1',
      'request_type': lastBody!['request_type'],
      'status': 'received',
      'created_at': now,
      'updated_at': now,
      'resolved_at': null,
    };
    requests.insert(0, request);
    return request;
  }
}

void main() {
  testWidgets(
    'privacy request controls fit a narrow screen at large text size',
    (tester) async {
      tester.view.physicalSize = const Size(320, 800);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      final api = _PrivacyApi();

      await tester.pumpWidget(
        MaterialApp(
          builder: (context, child) => MediaQuery(
            data: MediaQuery.of(context)
                .copyWith(textScaler: const TextScaler.linear(1.8)),
            child: child!,
          ),
          home: Scaffold(
            body: PrivacyRequestScreen(api: api, token: 'in-memory-test-token'),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Submit request'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('submits a structured request and displays its status', (
    tester,
  ) async {
    final semantics = tester.ensureSemantics();
    final api = _PrivacyApi();
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: PrivacyRequestScreen(api: api, token: 'in-memory-test-token'),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('No requests yet'), findsOneWidget);
    expect(
      find.textContaining('does not automatically export'),
      findsOneWidget,
    );

    await tester.tap(find.byKey(const Key('privacy-request-type')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Deletion request').last);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Submit request'));
    await tester.pumpAndSettle();

    expect(api.lastBody, {'request_type': 'deletion'});
    expect(find.text('Deletion request'), findsNWidgets(2));
    expect(find.text('Received'), findsOneWidget);
    expect(find.byType(TextField), findsNothing);
    expect(
      find.bySemanticsLabel(RegExp(r'Deletion request, Received, submitted')),
      findsOneWidget,
    );
    semantics.dispose();
  });
}
