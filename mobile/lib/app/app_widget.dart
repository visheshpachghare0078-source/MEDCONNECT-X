import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import '../features/auth/auth_screen.dart';
import '../features/doctor/doctor_dashboard.dart';
import '../features/patient/patient_dashboard.dart';
import '../models/account_user.dart';
import '../repositories/auth_repository.dart';
import '../services/firebase_messaging_service.dart';
import '../services/medconnect_api.dart';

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
  }

  void _signOut() {
    final token = _token;
    if (token != null) {
      unawaited(_endSession(token, _notifications));
    }
    setState(() {
      _token = null;
      _user = null;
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
    const brand = Color(0xff087e78);
    const navy = Color(0xff173b52);
    const muted = Color(0xff50666e);
    const outline = Color(0xffdce7e9);
    return MaterialApp(
      scaffoldMessengerKey: _messengerKey,
      title: 'MEDCONNECT X',
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      supportedLocales: const [Locale('en'), Locale('en', 'IN')],
      theme: ThemeData(
        colorScheme:
            ColorScheme.fromSeed(
              seedColor: brand,
              surface: const Color(0xfff8fbfc),
            ).copyWith(
              primary: brand,
              onPrimary: Colors.white,
              secondary: navy,
              onSecondary: Colors.white,
              surface: const Color(0xfff8fbfc),
              onSurface: navy,
              outline: outline,
              error: const Color(0xffb54745),
              errorContainer: const Color(0xffffe9e7),
              onErrorContainer: const Color(0xff8d302e),
            ),
        useMaterial3: true,
        scaffoldBackgroundColor: const Color(0xfff3f7f8),
        textTheme: const TextTheme(
          headlineSmall: TextStyle(
            color: navy,
            fontSize: 25,
            height: 1.15,
            fontWeight: FontWeight.w800,
            letterSpacing: -.55,
          ),
          titleLarge: TextStyle(
            color: navy,
            fontSize: 21,
            height: 1.2,
            fontWeight: FontWeight.w800,
            letterSpacing: -.35,
          ),
          titleMedium: TextStyle(
            color: navy,
            fontSize: 16,
            fontWeight: FontWeight.w700,
          ),
          titleSmall: TextStyle(
            color: navy,
            fontSize: 14,
            fontWeight: FontWeight.w700,
          ),
          bodyLarge: TextStyle(color: navy, height: 1.4),
          bodyMedium: TextStyle(color: navy, height: 1.35),
          bodySmall: TextStyle(color: muted, height: 1.35),
          labelLarge: TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
        ),
        appBarTheme: const AppBarTheme(
          backgroundColor: Color(0xfff3f7f8),
          foregroundColor: navy,
          surfaceTintColor: Colors.transparent,
          elevation: 0,
          scrolledUnderElevation: 0,
          centerTitle: false,
          toolbarHeight: 68,
        ),
        cardTheme: CardThemeData(
          color: Colors.white,
          elevation: 1,
          shadowColor: Color(0x12173b52),
          margin: EdgeInsets.zero,
          clipBehavior: Clip.antiAlias,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(22),
            side: const BorderSide(color: Color(0xffe3ecee)),
          ),
        ),
        inputDecorationTheme: InputDecorationTheme(
          filled: true,
          fillColor: Colors.white,
          contentPadding: const EdgeInsets.symmetric(
            horizontal: 16,
            vertical: 15,
          ),
          labelStyle: const TextStyle(color: muted),
          hintStyle: const TextStyle(color: Color(0xff526970)),
          prefixIconColor: muted,
          suffixIconColor: muted,
          border: OutlineInputBorder(
            borderRadius: BorderRadius.circular(16),
            borderSide: const BorderSide(color: outline),
          ),
          enabledBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(16),
            borderSide: const BorderSide(color: outline),
          ),
          focusedBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(16),
            borderSide: const BorderSide(color: brand, width: 1.6),
          ),
          errorBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(16),
            borderSide: const BorderSide(color: Color(0xffb54745)),
          ),
          focusedErrorBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(16),
            borderSide: const BorderSide(color: Color(0xffb54745), width: 1.6),
          ),
        ),
        filledButtonTheme: FilledButtonThemeData(
          style: FilledButton.styleFrom(
            minimumSize: const Size(48, 52),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(16),
            ),
            textStyle: const TextStyle(
              fontWeight: FontWeight.w700,
              fontSize: 14,
            ),
          ),
        ),
        outlinedButtonTheme: OutlinedButtonThemeData(
          style: OutlinedButton.styleFrom(
            minimumSize: const Size(48, 48),
            foregroundColor: navy,
            side: const BorderSide(color: outline),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(15),
            ),
            textStyle: const TextStyle(fontWeight: FontWeight.w700),
          ),
        ),
        progressIndicatorTheme: const ProgressIndicatorThemeData(
          color: brand,
          linearTrackColor: Color(0xffdcebe8),
          circularTrackColor: Color(0xffdcebe8),
        ),
        textButtonTheme: TextButtonThemeData(
          style: TextButton.styleFrom(
            foregroundColor: brand,
            minimumSize: const Size(48, 44),
            textStyle: const TextStyle(
              fontWeight: FontWeight.w700,
              fontSize: 13,
            ),
          ),
        ),
        snackBarTheme: SnackBarThemeData(
          behavior: SnackBarBehavior.floating,
          backgroundColor: navy,
          contentTextStyle: const TextStyle(color: Colors.white),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(14),
          ),
        ),
        tabBarTheme: TabBarThemeData(
          labelColor: brand,
          unselectedLabelColor: muted,
          dividerColor: Colors.transparent,
          indicator: BoxDecoration(
            color: const Color(0xffe3f2ef),
            borderRadius: BorderRadius.circular(14),
          ),
          labelStyle: const TextStyle(
            fontWeight: FontWeight.w700,
            fontSize: 12,
          ),
          unselectedLabelStyle: TextStyle(
            fontWeight: FontWeight.w600,
            fontSize: 12,
          ),
        ),
      ),
      home: _token == null || _user == null
          ? AuthScreen(api: _api, onAuthenticated: _signIn)
          : _user!['role'] == 'doctor'
          ? DoctorDashboard(
              key: ValueKey('dashboard-$_notificationRevision'),
              api: _api,
              token: _token!,
              user: _user!,
              initialTab: _notificationTab ?? 0,
              onSignOut: _signOut,
            )
          : PatientDashboard(
              key: ValueKey('dashboard-$_notificationRevision'),
              api: _api,
              token: _token!,
              user: _user!,
              initialTab: _notificationTab ?? 0,
              onSignOut: _signOut,
            ),
    );
  }
}
