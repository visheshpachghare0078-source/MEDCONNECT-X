import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import '../features/auth/auth_screen.dart';
import '../features/doctor/doctor_dashboard.dart';
import '../features/patient/patient_dashboard.dart';
import '../features/technician/technician_dashboard.dart';
import '../models/account_user.dart';
import '../repositories/auth_repository.dart';
import '../services/firebase_messaging_service.dart';
import '../services/medconnect_api.dart';
import '../services/profile_photo_cache.dart';
import '../theme/medconnect_design_system.dart';
import '../widgets/glass_components.dart';

class MedConnectApp extends StatefulWidget {
  const MedConnectApp({super.key});

  @override
  State<MedConnectApp> createState() => _MedConnectAppState();
}

class _MedConnectAppState extends State<MedConnectApp> {
  final _api = MedConnectApi();
  FirebaseMessagingService? _notifications;
  final _messengerKey = GlobalKey<ScaffoldMessengerState>();
  StreamSubscription<RemoteMessage>? _foregroundMessages;
  StreamSubscription<RemoteMessage>? _openedMessages;
  String? _token;
  Map<String, dynamic>? _user;
  int? _notificationTab;
  int _notificationRevision = 0;
  String? _pendingNotificationEvent;
  String? _pendingNotificationText;
  Map<String, dynamic> _preferences = const {
    'locale': 'en',
    'large_text': false,
    'high_contrast': false,
  };

  @override
  void initState() {
    super.initState();
    if (Firebase.apps.isNotEmpty) {
      _foregroundMessages = FirebaseMessaging.onMessage.listen((message) {
        final notification = message.notification;
        final text = notification?.body ?? notification?.title;
        if (text != null) {
          _messengerKey.currentState?.showSnackBar(
            SnackBar(content: Text(text)),
          );
        }
      });
      _openedMessages = FirebaseMessaging.onMessageOpenedApp.listen(
        _handleNotificationTap,
      );
      unawaited(_handleInitialNotification());
    }
  }

  @override
  void dispose() {
    unawaited(_foregroundMessages?.cancel());
    unawaited(_openedMessages?.cancel());
    super.dispose();
  }

  Future<void> _handleInitialNotification() async {
    try {
      final message = await FirebaseMessaging.instance.getInitialMessage();
      if (message != null) _handleNotificationTap(message);
    } catch (_) {
      // Notification taps must not prevent app startup.
    }
  }

  void _handleNotificationTap(RemoteMessage message) {
    final event = message.data['event'];
    if (event is String && event.isNotEmpty) {
      if (_user == null) {
        _pendingNotificationEvent = event;
      } else {
        _applyNotificationEvent(event);
      }
    }

    final notification = message.notification;
    final text = notification?.body ?? notification?.title;
    if (text != null) {
      if (_messengerKey.currentState == null) {
        _pendingNotificationText = text;
      } else {
        _messengerKey.currentState!.showSnackBar(SnackBar(content: Text(text)));
      }
    }
  }

  void _applyNotificationEvent(String event) {
    final tab = _notificationTabFor(event, _user?['role'] as String?);
    if (tab == null) return;
    setState(() {
      _notificationTab = tab;
      _notificationRevision++;
    });
  }

  int? _notificationTabFor(String event, String? role) {
    if (role != 'patient' && role != 'doctor') return null;
    if (event == 'connection_request' && role == 'doctor') return 1;
    if (event == 'connection_rejected' && role == 'patient') return 1;
    if (event == 'connection_accepted' || event == 'connection_revoked') {
      return 2;
    }
    if (event == 'chat_message') return 2;
    if (event.startsWith('appointment_')) return 3;
    if (event == 'prescription_created' && role == 'patient') return 4;
    if (event == 'visit_summary_created' && role == 'patient') return 4;
    return null;
  }

  void _signIn(AuthSession session) {
    final token = session.accessToken;
    final user = session.user.toJson();
    final pendingEvent = _pendingNotificationEvent;
    final pendingText = _pendingNotificationText;
    setState(() {
      _token = token;
      _user = user;
      _notificationTab = pendingEvent == null
          ? 0
          : _notificationTabFor(pendingEvent, user['role'] as String?);
      if (pendingEvent != null && _notificationTab != null) {
        _notificationRevision++;
      }
    });
    _pendingNotificationEvent = null;
    _pendingNotificationText = null;
    if (pendingText != null) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        _messengerKey.currentState?.showSnackBar(
          SnackBar(content: Text(pendingText)),
        );
      });
    }
    if (Firebase.apps.isNotEmpty) {
      _notifications ??= FirebaseMessagingService();
      unawaited(_notifications!.registerDevice(api: _api, accessToken: token));
    }
    unawaited(_loadPreferences(token));
  }

  Future<void> _loadPreferences(String token) async {
    try {
      final result = await _api.get('preferences', token: token);
      if (mounted && token == _token) {
        setState(() => _preferences = Map<String, dynamic>.from(result as Map));
      }
    } catch (_) {
      // Preferences are optional for an existing account or temporarily offline.
    }
  }

  void _updatePreferences(Map<String, dynamic> value) {
    if (mounted) setState(() => _preferences = value);
  }

  void _signOut() {
    unawaited(ProfilePhotoCache.clear());
    final token = _token;
    if (token != null) {
      unawaited(_endSession(token, _notifications));
    }
    setState(() {
      _token = null;
      _user = null;
      _preferences = const {
        'locale': 'en',
        'large_text': false,
        'high_contrast': false,
      };
      _notificationTab = null;
      _pendingNotificationEvent = null;
      _pendingNotificationText = null;
      _notificationRevision++;
    });
  }

  Future<void> _endSession(
    String token,
    FirebaseMessagingService? notifications,
  ) async {
    if (notifications != null) {
      try {
        await notifications.unregisterDevice(api: _api, accessToken: token);
      } catch (_) {
        // A push-token cleanup failure must not prevent session revocation.
      }
    }
    try {
      await AuthRepository(_api).signOut(token);
    } catch (_) {
      // Local sign-out is immediate; the token also expires after its short TTL.
    }
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      scaffoldMessengerKey: _messengerKey,
      title: 'MEDCONNECT X',
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      supportedLocales: const [
        Locale('en'),
        Locale('en', 'IN'),
        Locale('hi'),
        Locale('mr'),
      ],
      locale: Locale(_preferences['locale'] as String? ?? 'en'),
      theme: buildMedConnectTheme(brightness: Brightness.light),
      darkTheme: buildMedConnectTheme(brightness: Brightness.dark),
      themeMode: ThemeMode.system,
      builder: (context, child) {
        final baseTheme = Theme.of(context);
        final highContrast = _preferences['high_contrast'] as bool? ?? false;
        final isDark = baseTheme.brightness == Brightness.dark;
        final effectiveTheme = highContrast
            ? baseTheme.copyWith(
                colorScheme: baseTheme.colorScheme.copyWith(
                  primary: isDark
                      ? const Color(0xff9be4dc)
                      : const Color(0xff00514d),
                  secondary: isDark
                      ? const Color(0xfff0f6f7)
                      : const Color(0xff102e43),
                  outline: isDark
                      ? const Color(0xffd5e3e7)
                      : const Color(0xff526970),
                  onSurface: isDark
                      ? const Color(0xfff7fbfc)
                      : const Color(0xff071d29),
                ),
                cardTheme: baseTheme.cardTheme.copyWith(
                  color: isDark
                      ? const Color(0xff142834)
                      : const Color(0xfff8fbfc),
                ),
                inputDecorationTheme: baseTheme.inputDecorationTheme.copyWith(
                  fillColor: isDark ? const Color(0xff1b3441) : Colors.white,
                ),
              )
            : baseTheme;
        final systemScaler = MediaQuery.textScalerOf(context);
        final textScaler = (_preferences['large_text'] as bool? ?? false)
            ? _PreferenceTextScaler(systemScaler, 1.15)
            : systemScaler;
        return Theme(
          data: effectiveTheme,
          child: MediaQuery(
            data: MediaQuery.of(context)
                .copyWith(textScaler: textScaler, highContrast: highContrast),
            child: WellnessBackdrop(child: child ?? const SizedBox.shrink()),
          ),
        );
      },
      home: _token == null || _user == null
          ? AuthScreen(api: _api, onAuthenticated: _signIn)
          : _user!['role'] == 'radiology_technician'
          ? TechnicianDashboard(
              key: ValueKey('tech-dashboard-$_notificationRevision'),
              api: _api,
              token: _token!,
              user: _user!,
              onSignOut: _signOut,
            )
          : _user!['role'] == 'doctor'
          ? DoctorDashboard(
              key: ValueKey('dashboard-$_notificationRevision'),
              api: _api,
              token: _token!,
              user: _user!,
              initialTab: _notificationTab ?? 0,
              onSignOut: _signOut,
              onPreferencesChanged: _updatePreferences,
            )
          : PatientDashboard(
              key: ValueKey('dashboard-$_notificationRevision'),
              api: _api,
              token: _token!,
              user: _user!,
              initialTab: _notificationTab ?? 0,
              onSignOut: _signOut,
              onPreferencesChanged: _updatePreferences,
            ),
    );
  }
}

class _PreferenceTextScaler extends TextScaler {
  const _PreferenceTextScaler(this.delegate, this.factor);
  final TextScaler delegate;
  final double factor;

  @override
  double scale(double fontSize) => delegate.scale(fontSize) * factor;

  @override
  double get textScaleFactor => delegate.scale(14) / 14 * factor;

  @override
  bool operator ==(Object other) =>
      other is _PreferenceTextScaler &&
      other.delegate == delegate &&
      other.factor == factor;

  @override
  int get hashCode => Object.hash(delegate, factor);
}
