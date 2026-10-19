import 'dart:async';

import 'package:firebase_messaging/firebase_messaging.dart';

import 'medconnect_api.dart';

class FirebaseMessagingService {
  final FirebaseMessaging _messaging = FirebaseMessaging.instance;
  StreamSubscription<String>? _tokenRefreshSubscription;
  String? _registeredToken;
  MedConnectApi? _api;
  String? _accessToken;

  Future<void> registerDevice({
    required MedConnectApi api,
    required String accessToken,
  }) async {
    _api = api;
    _accessToken = accessToken;

    try {
      final permission = await _messaging.requestPermission();
      if (permission.authorizationStatus == AuthorizationStatus.denied) return;

      // The backend sends with firebase_admin.messaging.send(), which expects
      // an FCM registration token rather than the Firebase Installation ID.
      // ignore: deprecated_member_use
      final token = await _messaging.getToken();
      if (token != null) await _syncToken(token);

      await _tokenRefreshSubscription?.cancel();
      // Keep tracking FCM registration-token rotation until the backend moves
      // to Firebase Installation ID direct-send support.
      // ignore: deprecated_member_use
      _tokenRefreshSubscription = _messaging.onTokenRefresh.listen((token) {
        unawaited(_syncToken(token));
      });
    } catch (_) {
      // Push setup should not prevent the user from signing in.
    }
  }

  Future<void> unregisterDevice({
    required MedConnectApi api,
    required String accessToken,
  }) async {
    await _tokenRefreshSubscription?.cancel();
    _tokenRefreshSubscription = null;

    final token = _registeredToken;
    _registeredToken = null;
    _api = null;
    _accessToken = null;
    if (token == null) return;

    try {
      await api.delete(
        'notifications/device-token',
        token: accessToken,
        body: {'token': token},
      );
    } catch (_) {
      // A later sign-in will re-associate the device token with its user.
    }
  }

  Future<void> _syncToken(String token) async {
    final api = _api;
    final accessToken = _accessToken;
    if (api == null || accessToken == null) return;

    try {
      await api.put(
        'notifications/device-token',
        token: accessToken,
        body: {'token': token},
      );
      _registeredToken = token;
    } catch (_) {
      // Token registration can be retried after the next sign-in.
    }
  }
}
