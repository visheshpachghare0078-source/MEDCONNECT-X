import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/material.dart';

import 'firebase_options.dart';
import 'screens/video_call_screen.dart';
import 'services/firebase_messaging_service.dart';
import 'services/medconnect_api.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp(options: DefaultFirebaseOptions.currentPlatform);
  runApp(const MedConnectApp());
}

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
    return null;
  }

  void _signIn(String token, Map<String, dynamic> user) {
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
      await _api.post('logout', token: token);
    } catch (_) {
      // Local sign-out is immediate; the token also expires after its short TTL.
    }
  }

  @override
  Widget build(BuildContext context) {
    const brand = Color(0xff087e78);
    const navy = Color(0xff173b52);
    const muted = Color(0xff687f89);
    const outline = Color(0xffdce7e9);
    return MaterialApp(
      scaffoldMessengerKey: _messengerKey,
      title: 'MEDCONNECT X',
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
          hintStyle: const TextStyle(color: Color(0xff8b9da4)),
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
            fontSize: 11,
          ),
          unselectedLabelStyle: TextStyle(
            fontWeight: FontWeight.w600,
            fontSize: 11,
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

class AuthScreen extends StatefulWidget {
  const AuthScreen({
    required this.api,
    required this.onAuthenticated,
    super.key,
  });

  final MedConnectApi api;
  final void Function(String token, Map<String, dynamic> user) onAuthenticated;

  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  final _formKey = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _name = TextEditingController();
  bool _register = false;
  bool _busy = false;
  bool _obscurePassword = true;
  String _role = 'patient';
  String? _error;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    _name.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = _register
          ? await widget.api.post(
              'register',
              body: {
                'email': _email.text.trim(),
                'password': _password.text,
                'full_name': _name.text.trim(),
                'role': _role,
              },
            )
          : await widget.api.post(
              'login',
              body: {'email': _email.text.trim(), 'password': _password.text},
            );
      final response = Map<String, dynamic>.from(result as Map);
      final user = Map<String, dynamic>.from(response['user'] as Map);
      if (user['role'] == 'admin') {
        throw const ApiException(
          'Use the MEDCONNECT X Admin dashboard to review credentials.',
        );
      }
      widget.onAuthenticated(response['access_token'] as String, user);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Something went wrong. Please try again.');
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Card(
                elevation: 4,
                shadowColor: const Color(0xff173b52).withValues(alpha: .09),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(26),
                  side: const BorderSide(color: Color(0xffe3ecee)),
                ),
                child: Padding(
                  padding: const EdgeInsets.all(24),
                  child: Form(
                    key: _formKey,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Container(
                          padding: const EdgeInsets.all(14),
                          decoration: BoxDecoration(
                            gradient: const LinearGradient(
                              colors: [Color(0xff087e78), Color(0xff116b70)],
                              begin: Alignment.topLeft,
                              end: Alignment.bottomRight,
                            ),
                            borderRadius: BorderRadius.circular(20),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              Container(
                                padding: const EdgeInsets.symmetric(
                                  horizontal: 8,
                                  vertical: 5,
                                ),
                                decoration: BoxDecoration(
                                  color: Colors.white,
                                  borderRadius: BorderRadius.circular(13),
                                ),
                                child: Image.asset(
                                  'assets/branding/medconnect_logo.png',
                                  height: 54,
                                  fit: BoxFit.contain,
                                  semanticLabel: 'MEDCONNECT X',
                                ),
                              ),
                              const SizedBox(height: 10),
                              const Text(
                                'Care, connected.',
                                textAlign: TextAlign.center,
                                style: TextStyle(
                                  color: Color(0xffe0f1ee),
                                  fontSize: 12,
                                  fontWeight: FontWeight.w600,
                                  letterSpacing: .2,
                                ),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(height: 25),
                        Text(
                          _register ? 'Create your account' : 'Welcome back',
                          style: Theme.of(context).textTheme.headlineSmall
                              ?.copyWith(
                                color: const Color(0xff173b52),
                                fontWeight: FontWeight.w800,
                                letterSpacing: -.5,
                              ),
                        ),
                        const SizedBox(height: 7),
                        Text(
                          'Secure care coordination for patients and doctors.',
                          style: TextStyle(
                            color: Colors.blueGrey.shade700,
                            height: 1.45,
                          ),
                        ),
                        const SizedBox(height: 26),
                        if (_register) ...[
                          TextFormField(
                            controller: _name,
                            decoration: const InputDecoration(
                              labelText: 'Full name',
                              prefixIcon: Icon(Icons.person_outline_rounded),
                            ),
                            textCapitalization: TextCapitalization.words,
                            textInputAction: TextInputAction.next,
                            autofillHints: const [AutofillHints.name],
                            validator: (value) =>
                                value == null || value.trim().isEmpty
                                ? 'Enter your name.'
                                : null,
                          ),
                          const SizedBox(height: 14),
                          DropdownButtonFormField<String>(
                            initialValue: _role,
                            decoration: const InputDecoration(
                              labelText: 'I am a',
                              prefixIcon: Icon(Icons.badge_outlined),
                            ),
                            items: const [
                              DropdownMenuItem(
                                value: 'patient',
                                child: Text('Patient'),
                              ),
                              DropdownMenuItem(
                                value: 'doctor',
                                child: Text('Doctor'),
                              ),
                            ],
                            onChanged: (value) =>
                                setState(() => _role = value ?? 'patient'),
                          ),
                          const SizedBox(height: 14),
                        ],
                        TextFormField(
                          controller: _email,
                          decoration: const InputDecoration(
                            labelText: 'Email address',
                            prefixIcon: Icon(Icons.alternate_email_rounded),
                          ),
                          keyboardType: TextInputType.emailAddress,
                          autocorrect: false,
                          textInputAction: TextInputAction.next,
                          autofillHints: const [AutofillHints.email],
                          validator: (value) =>
                              value == null || !value.contains('@')
                              ? 'Enter a valid email.'
                              : null,
                        ),
                        const SizedBox(height: 14),
                        TextFormField(
                          controller: _password,
                          decoration: InputDecoration(
                            labelText: 'Password',
                            prefixIcon: const Icon(Icons.lock_outline_rounded),
                            suffixIcon: IconButton(
                              tooltip: _obscurePassword
                                  ? 'Show password'
                                  : 'Hide password',
                              onPressed: () => setState(
                                () => _obscurePassword = !_obscurePassword,
                              ),
                              icon: Icon(
                                _obscurePassword
                                    ? Icons.visibility_outlined
                                    : Icons.visibility_off_outlined,
                              ),
                            ),
                          ),
                          obscureText: _obscurePassword,
                          textInputAction: TextInputAction.done,
                          autofillHints: const [AutofillHints.password],
                          validator: (value) =>
                              value == null || value.length < 8
                              ? 'Use at least 8 characters.'
                              : null,
                        ),
                        if (_error != null) ...[
                          const SizedBox(height: 14),
                          _Notice(message: _error!, isError: true),
                        ],
                        const SizedBox(height: 22),
                        FilledButton(
                          onPressed: _busy ? null : _submit,
                          child: _ButtonLabel(
                            label: _register ? 'Create account' : 'Sign in',
                            busy: _busy,
                          ),
                        ),
                        TextButton(
                          onPressed: _busy
                              ? null
                              : () => setState(() {
                                  _register = !_register;
                                  _error = null;
                                }),
                          child: Text(
                            _register
                                ? 'Already have an account? Sign in'
                                : 'New to MEDCONNECT X? Create an account',
                            textAlign: TextAlign.center,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class PatientDashboard extends StatefulWidget {
  const PatientDashboard({
    required this.api,
    required this.token,
    required this.user,
    this.initialTab = 0,
    required this.onSignOut,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final Map<String, dynamic> user;
  final int initialTab;
  final VoidCallback onSignOut;

  @override
  State<PatientDashboard> createState() => _PatientDashboardState();
}

class _PatientDashboardState extends State<PatientDashboard> {
  final _search = TextEditingController();
  List<Map<String, dynamic>> _doctors = [];
  List<Map<String, dynamic>> _requests = [];
  List<Map<String, dynamic>> _connections = [];
  List<Map<String, dynamic>> _appointments = [];
  List<Map<String, dynamic>> _medicalRecords = [];
  List<Map<String, dynamic>> _prescriptions = [];
  bool _loading = true;
  String? _error;
  String? _busyId;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  List<Map<String, dynamic>> _asRecords(dynamic value) => (value as List)
      .map((item) => Map<String, dynamic>.from(item as Map))
      .toList();

  Future<void> _load() async {
    if (!mounted) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final query = _search.text.trim();
      final results = await Future.wait([
        widget.api.get(
          'doctors',
          token: widget.token,
          query: query.isEmpty ? null : {'query': query},
        ),
        widget.api.get('connections/requests/outgoing', token: widget.token),
        widget.api.get('connections', token: widget.token),
        widget.api.get('appointments', token: widget.token),
        widget.api.get('medical-records', token: widget.token),
        widget.api.get('prescriptions', token: widget.token),
      ]);
      if (!mounted) return;
      setState(() {
        _doctors = _asRecords(results[0]);
        _requests = _asRecords(results[1]);
        _connections = _asRecords(results[2]);
        _appointments = _asRecords(results[3]);
        _medicalRecords = _asRecords(results[4]);
        _prescriptions = _asRecords(results[5]);
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Unable to load your care dashboard.');
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Map<String, Map<String, dynamic>> get _latestRequestByDoctor {
    final latest = <String, Map<String, dynamic>>{};
    for (final request in _requests) {
      latest.putIfAbsent(request['doctor_id'] as String, () => request);
    }
    return latest;
  }

  Future<void> _requestConnection(String doctorId) async {
    setState(() => _busyId = doctorId);
    try {
      await widget.api.post(
        'connections/requests',
        token: widget.token,
        body: {'doctor_id': doctorId},
      );
      if (mounted) _showMessage('Connection request sent.');
      await _load();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _busyId = null);
    }
  }

  Future<void> _revoke(String connectionId) async {
    setState(() => _busyId = connectionId);
    try {
      await widget.api.delete('connections/$connectionId', token: widget.token);
      if (mounted) _showMessage('Connection access revoked.');
      await _load();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _busyId = null);
    }
  }

  Future<void> _openChat(Map<String, dynamic> connection) async {
    await Navigator.of(context).push<void>(
      MaterialPageRoute<void>(
        builder: (_) => ChatScreen(
          api: widget.api,
          token: widget.token,
          connectionId: connection['id'] as String,
          peerName: connection['doctor_name'] as String,
          userId: widget.user['id'] as String,
        ),
      ),
    );
  }

  Future<void> _scheduleAppointment(Map<String, dynamic> connection) async {
    final now = DateTime.now();
    final initial = now.add(const Duration(days: 1));
    final date = await showDatePicker(
      context: context,
      initialDate: initial,
      firstDate: now,
      lastDate: now.add(const Duration(days: 365)),
    );
    if (date == null || !mounted) return;
    final time = await showTimePicker(
      context: context,
      initialTime: TimeOfDay.fromDateTime(initial),
    );
    if (time == null || !mounted) return;
    final start = DateTime(
      date.year,
      date.month,
      date.day,
      time.hour,
      time.minute,
    );
    if (!start.isAfter(DateTime.now())) {
      _showMessage('Choose a future appointment time.', isError: true);
      return;
    }
    setState(() => _busyId = connection['id'] as String);
    try {
      await widget.api.post(
        'appointments',
        token: widget.token,
        body: {
          'connection_id': connection['id'],
          'starts_at': start.toUtc().toIso8601String(),
          'ends_at': start
              .add(const Duration(minutes: 60))
              .toUtc()
              .toIso8601String(),
        },
      );
      if (mounted) _showMessage('Appointment request sent.');
      await _load();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _busyId = null);
    }
  }

  Future<void> _cancelAppointment(String appointmentId) async {
    setState(() => _busyId = appointmentId);
    try {
      await widget.api.delete(
        'appointments/$appointmentId',
        token: widget.token,
      );
      if (mounted) _showMessage('Appointment cancelled.');
      await _load();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _busyId = null);
    }
  }

  Future<void> _joinVideoCall(Map<String, dynamic> appointment) async {
    await Navigator.of(context).push<void>(
      MaterialPageRoute<void>(
        builder: (_) => VideoCallScreen(
          api: widget.api,
          token: widget.token,
          appointmentId: appointment['id'] as String,
          peerName: appointment['doctor_name'] as String,
        ),
      ),
    );
  }

  Future<void> _addMedicalRecord() async {
    final titleController = TextEditingController();
    final notesController = TextEditingController();
    final formKey = GlobalKey<FormState>();
    var category = 'visit_summary';
    var recordedOn = DateTime.now();

    final record = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, setDialogState) => AlertDialog(
          title: const Text('Add a health record'),
          content: SingleChildScrollView(
            child: Form(
              key: formKey,
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  TextFormField(
                    controller: titleController,
                    maxLength: 160,
                    decoration: const InputDecoration(labelText: 'Title'),
                    validator: (value) => value == null || value.trim().isEmpty
                        ? 'Enter a title.'
                        : null,
                  ),
                  const SizedBox(height: 10),
                  DropdownButtonFormField<String>(
                    initialValue: category,
                    decoration: const InputDecoration(labelText: 'Type'),
                    items: const [
                      DropdownMenuItem(
                        value: 'visit_summary',
                        child: Text('Visit summary'),
                      ),
                      DropdownMenuItem(
                        value: 'lab_result',
                        child: Text('Lab result'),
                      ),
                      DropdownMenuItem(
                        value: 'prescription',
                        child: Text('Prescription'),
                      ),
                      DropdownMenuItem(
                        value: 'imaging',
                        child: Text('Imaging'),
                      ),
                      DropdownMenuItem(value: 'other', child: Text('Other')),
                    ],
                    onChanged: (value) {
                      if (value != null) {
                        setDialogState(() => category = value);
                      }
                    },
                  ),
                  const SizedBox(height: 10),
                  Align(
                    alignment: Alignment.centerLeft,
                    child: TextButton.icon(
                      onPressed: () async {
                        final picked = await showDatePicker(
                          context: dialogContext,
                          initialDate: recordedOn,
                          firstDate: DateTime(1900),
                          lastDate: DateTime.now(),
                        );
                        if (picked != null) {
                          setDialogState(() => recordedOn = picked);
                        }
                      },
                      icon: const Icon(Icons.calendar_today_outlined),
                      label: Text(
                        'Date: ${_dateLabel(recordedOn.toIso8601String())}',
                      ),
                    ),
                  ),
                  TextFormField(
                    controller: notesController,
                    minLines: 2,
                    maxLines: 4,
                    maxLength: 4000,
                    decoration: const InputDecoration(
                      labelText: 'Notes (optional)',
                      alignLabelWithHint: true,
                    ),
                  ),
                ],
              ),
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () {
                if (!formKey.currentState!.validate()) return;
                final date = recordedOn;
                Navigator.of(dialogContext).pop({
                  'title': titleController.text.trim(),
                  'category': category,
                  'recorded_on':
                      '${date.year.toString().padLeft(4, '0')}-${date.month.toString().padLeft(2, '0')}-${date.day.toString().padLeft(2, '0')}',
                  'notes': notesController.text.trim().isEmpty
                      ? null
                      : notesController.text.trim(),
                });
              },
              child: const Text('Save record'),
            ),
          ],
        ),
      ),
    );
    titleController.dispose();
    notesController.dispose();
    if (record == null || !mounted) return;

    setState(() => _busyId = 'medical-record');
    try {
      await widget.api.post(
        'medical-records',
        token: widget.token,
        body: record,
      );
      if (mounted) _showMessage('Health record saved.');
      await _load();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _busyId = null);
    }
  }

  void _showMessage(String message, {bool isError = false}) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(message),
        backgroundColor: isError ? Theme.of(context).colorScheme.error : null,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 5,
      initialIndex: widget.initialTab,
      child: Scaffold(
        appBar: _DashboardAppBar(
          user: widget.user,
          onRefresh: _loading ? null : _load,
          onSignOut: widget.onSignOut,
        ),
        bottomNavigationBar: const _DashboardTabs(
          tabs: [
            Tab(icon: Icon(Icons.search_rounded), text: 'Find care'),
            Tab(icon: Icon(Icons.outgoing_mail), text: 'Requests'),
            Tab(icon: Icon(Icons.link_rounded), text: 'Connected'),
            Tab(icon: Icon(Icons.calendar_month_outlined), text: 'Visits'),
            Tab(icon: Icon(Icons.folder_open_outlined), text: 'Records'),
          ],
        ),
        body: Column(
          children: [
            if (_error != null) _ErrorBanner(message: _error!, onRetry: _load),
            Expanded(
              child: _loading && _doctors.isEmpty
                  ? const _LoadingState(message: 'Loading your care dashboard')
                  : TabBarView(
                      children: [
                        _buildDirectory(),
                        _buildRequests(),
                        _buildConnections(),
                        _buildAppointments(),
                        _buildMedicalRecords(),
                      ],
                    ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildDirectory() {
    final latest = _latestRequestByDoctor;
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(18, 8, 18, 24),
        children: [
          const _IntroPanel(
            icon: Icons.health_and_safety_outlined,
            eyebrow: 'CARE, CONNECTED',
            title: 'Find care that fits you',
            subtitle:
                'Connect with verified doctors and keep your care team close.',
          ),
          const SizedBox(height: 20),
          TextField(
            controller: _search,
            textInputAction: TextInputAction.search,
            onSubmitted: (_) => _load(),
            decoration: InputDecoration(
              hintText: 'Search doctors by name',
              prefixIcon: const Icon(Icons.search_rounded),
              suffixIcon: IconButton(
                tooltip: 'Search',
                onPressed: _load,
                icon: const Icon(Icons.arrow_forward_rounded),
              ),
            ),
          ),
          const SizedBox(height: 22),
          const _SectionHeading(
            title: 'Verified doctors',
            subtitle: 'Credentials reviewed by our team',
          ),
          const SizedBox(height: 12),
          if (_doctors.isEmpty)
            const _EmptyCard(
              icon: Icons.medical_services_outlined,
              title: 'No doctors found',
              subtitle: 'Try another name or check back later.',
            )
          else
            ..._doctors.map((doctor) {
              final id = doctor['doctor_id'] as String;
              final status = latest[id]?['status'] as String?;
              final hasActive = status == 'pending' || status == 'accepted';
              return Card(
                margin: const EdgeInsets.only(bottom: 11),
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Row(
                    children: [
                      CircleAvatar(
                        radius: 25,
                        backgroundColor: const Color(0xffe7f4f1),
                        foregroundColor: Theme.of(context).colorScheme.primary,
                        child: Text(
                          _firstCharacter(doctor['name'] as String),
                          style: const TextStyle(fontWeight: FontWeight.w800),
                        ),
                      ),
                      const SizedBox(width: 14),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              doctor['name'] as String,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontWeight: FontWeight.w800,
                                fontSize: 15,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              doctor['specialty'] as String,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: TextStyle(
                                color: Colors.blueGrey.shade600,
                                fontSize: 13,
                              ),
                            ),
                            const SizedBox(height: 6),
                            const _VerifiedLabel(),
                          ],
                        ),
                      ),
                      const SizedBox(width: 10),
                      if (hasActive)
                        _StatusChip(status: status!)
                      else
                        FilledButton.tonal(
                          style: FilledButton.styleFrom(
                            minimumSize: const Size(0, 42),
                            padding: const EdgeInsets.symmetric(horizontal: 13),
                          ),
                          onPressed: _busyId == id
                              ? null
                              : () => _requestConnection(id),
                          child: _ButtonLabel(
                            label: status == null ? 'Request' : 'Again',
                            busy: _busyId == id,
                            color: Theme.of(context).colorScheme.primary,
                          ),
                        ),
                    ],
                  ),
                ),
              );
            }),
        ],
      ),
    );
  }

  Widget _buildRequests() => RefreshIndicator(
    onRefresh: _load,
    child: ListView(
      padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
      children: [
        const _SectionHeading(
          title: 'Your requests',
          subtitle: 'Track the status of your care connections',
        ),
        const SizedBox(height: 16),
        if (_requests.isEmpty)
          const _EmptyCard(
            icon: Icons.outgoing_mail,
            title: 'No requests yet',
            subtitle: 'Find a verified doctor to start a connection.',
          )
        else
          ..._requests.map(
            (request) => Card(
              margin: const EdgeInsets.only(bottom: 10),
              child: ListTile(
                title: Text(request['doctor_name'] as String),
                subtitle: Text(
                  '${request['specialty']} · Sent ${_dateLabel(request['requested_at'])}',
                ),
                leading: const CircleAvatar(child: Icon(Icons.person_outline)),
                trailing: _requestCanBeWithdrawn(request['status'] as String)
                    ? TextButton(
                        onPressed: _busyId == request['id']
                            ? null
                            : () => _revoke(request['id'] as String),
                        child: Text(
                          _busyId == request['id'] ? 'Saving…' : 'Withdraw',
                        ),
                      )
                    : _StatusChip(status: request['status'] as String),
              ),
            ),
          ),
      ],
    ),
  );

  Widget _buildConnections() => RefreshIndicator(
    onRefresh: _load,
    child: ListView(
      padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
      children: [
        const _SectionHeading(
          title: 'Connected doctors',
          subtitle: 'Your active care team',
        ),
        const SizedBox(height: 16),
        if (_connections.isEmpty)
          const _EmptyCard(
            icon: Icons.link_off,
            title: 'No active connections',
            subtitle: 'Accepted doctor connections will appear here.',
          )
        else
          ..._connections.map(
            (connection) => Card(
              margin: const EdgeInsets.only(bottom: 10),
              child: Column(
                children: [
                  ListTile(
                    title: Text(connection['doctor_name'] as String),
                    subtitle: Text(connection['specialty'] as String),
                    leading: const CircleAvatar(
                      child: Icon(Icons.verified_user_outlined),
                    ),
                    trailing: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        IconButton(
                          tooltip: 'Message doctor',
                          onPressed: () => _openChat(connection),
                          icon: const Icon(Icons.chat_bubble_outline_rounded),
                        ),
                        IconButton(
                          tooltip: 'Request appointment',
                          onPressed: _busyId == connection['id']
                              ? null
                              : () => _scheduleAppointment(connection),
                          icon: const Icon(Icons.calendar_month_outlined),
                        ),
                      ],
                    ),
                  ),
                  Align(
                    alignment: Alignment.centerRight,
                    child: TextButton(
                      onPressed: _busyId == connection['id']
                          ? null
                          : () => _revoke(connection['id'] as String),
                      child: Text(
                        _busyId == connection['id']
                            ? 'Saving…'
                            : 'Revoke connection',
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
      ],
    ),
  );

  Widget _buildAppointments() => RefreshIndicator(
    onRefresh: _load,
    child: ListView(
      padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
      children: [
        const _SectionHeading(
          title: 'Your appointments',
          subtitle: 'Requests and confirmed visits with your care team',
        ),
        const SizedBox(height: 16),
        if (_appointments.isEmpty)
          const _EmptyCard(
            icon: Icons.calendar_month_outlined,
            title: 'No appointments yet',
            subtitle: 'Request a 60-minute visit from a connected doctor.',
          )
        else
          ..._appointments.map(
            (appointment) => Card(
              margin: const EdgeInsets.only(bottom: 10),
              child: Column(
                children: [
                  ListTile(
                    title: Text(appointment['doctor_name'] as String),
                    subtitle: Text(
                      '${_appointmentTime(appointment['starts_at'] as String)} · ${appointment['specialty']}',
                    ),
                    leading: const CircleAvatar(
                      child: Icon(Icons.medical_services_outlined),
                    ),
                    trailing: _StatusChip(
                      status: appointment['status'] as String,
                    ),
                  ),
                  if (appointment['status'] == 'confirmed')
                    Align(
                      alignment: Alignment.centerRight,
                      child: TextButton.icon(
                        onPressed: () => _joinVideoCall(appointment),
                        icon: const Icon(Icons.video_call_outlined),
                        label: const Text('Join video call'),
                      ),
                    ),
                  if (appointment['status'] == 'pending' ||
                      appointment['status'] == 'confirmed')
                    Align(
                      alignment: Alignment.centerRight,
                      child: TextButton(
                        onPressed: _busyId == appointment['id']
                            ? null
                            : () => _cancelAppointment(
                                appointment['id'] as String,
                              ),
                        child: Text(
                          _busyId == appointment['id']
                              ? 'Saving…'
                              : 'Cancel appointment',
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ),
      ],
    ),
  );

  Widget _buildMedicalRecords() => RefreshIndicator(
    onRefresh: _load,
    child: ListView(
      padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
      children: [
        const _SectionHeading(
          title: 'Your health records',
          subtitle: 'Keep short notes about visits, tests, and prescriptions',
        ),
        const SizedBox(height: 10),
        const Text(
          'Doctors can view these records while they are connected to your care.',
          style: TextStyle(color: Color(0xff687f89), height: 1.4),
        ),
        const SizedBox(height: 16),
        FilledButton.icon(
          onPressed: _busyId == 'medical-record' ? null : _addMedicalRecord,
          icon: const Icon(Icons.add_rounded),
          label: _ButtonLabel(
            label: 'Add a record',
            busy: _busyId == 'medical-record',
          ),
        ),
        const SizedBox(height: 16),
        if (_medicalRecords.isEmpty)
          const _EmptyCard(
            icon: Icons.folder_open_outlined,
            title: 'No records yet',
            subtitle: 'Add a visit note, lab result, or prescription summary.',
          )
        else
          ..._medicalRecords.map(
            (record) => _MedicalRecordCard(record: record),
          ),
        const SizedBox(height: 18),
        const Divider(height: 1),
        const SizedBox(height: 18),
        const _SectionHeading(
          title: 'Your medications',
          subtitle: 'Prescription details shared by your connected doctors',
        ),
        const SizedBox(height: 16),
        if (_prescriptions.isEmpty)
          const _EmptyCard(
            icon: Icons.medication_outlined,
            title: 'No prescriptions yet',
            subtitle: 'New prescriptions from your care team will appear here.',
          )
        else
          ..._prescriptions.map(
            (prescription) => _PrescriptionCard(prescription: prescription),
          ),
      ],
    ),
  );
}

class DoctorDashboard extends StatefulWidget {
  const DoctorDashboard({
    required this.api,
    required this.token,
    required this.user,
    this.initialTab = 0,
    required this.onSignOut,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final Map<String, dynamic> user;
  final int initialTab;
  final VoidCallback onSignOut;

  @override
  State<DoctorDashboard> createState() => _DoctorDashboardState();
}

class _DoctorDashboardState extends State<DoctorDashboard> {
  final _specialty = TextEditingController();
  final _license = TextEditingController();
  final _region = TextEditingController();
  Map<String, dynamic>? _verification;
  List<Map<String, dynamic>> _requests = [];
  List<Map<String, dynamic>> _connections = [];
  List<Map<String, dynamic>> _appointments = [];
  bool _loading = true;
  bool _submitting = false;
  String? _busyId;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _specialty.dispose();
    _license.dispose();
    _region.dispose();
    super.dispose();
  }

  List<Map<String, dynamic>> _asRecords(dynamic value) => (value as List)
      .map((item) => Map<String, dynamic>.from(item as Map))
      .toList();

  Future<void> _load() async {
    if (!mounted) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      Map<String, dynamic>? verification;
      try {
        final result = await widget.api.get(
          'doctor-verifications/me',
          token: widget.token,
        );
        verification = Map<String, dynamic>.from(result as Map);
      } on ApiException catch (error) {
        if (error.statusCode != 404) rethrow;
      }
      List<Map<String, dynamic>> requests = [];
      List<Map<String, dynamic>> connections = [];
      List<Map<String, dynamic>> appointments = [];
      if (verification?['status'] == 'approved') {
        final results = await Future.wait([
          widget.api.get('connections/requests/incoming', token: widget.token),
          widget.api.get('connections', token: widget.token),
          widget.api.get('appointments', token: widget.token),
        ]);
        requests = _asRecords(results[0]);
        connections = _asRecords(results[1]);
        appointments = _asRecords(results[2]);
      }
      if (!mounted) return;
      setState(() {
        _verification = verification;
        _requests = requests;
        _connections = connections;
        _appointments = appointments;
      });
      if (verification != null && _specialty.text.isEmpty) {
        _specialty.text = verification['specialty'] as String? ?? '';
        _license.text = verification['license_number'] as String? ?? '';
        _region.text = verification['issuing_region'] as String? ?? '';
      }
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Unable to load your doctor dashboard.');
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _submitVerification() async {
    if (_specialty.text.trim().isEmpty ||
        _license.text.trim().isEmpty ||
        _region.text.trim().isEmpty) {
      _showMessage('Complete all credential fields.', isError: true);
      return;
    }
    setState(() => _submitting = true);
    try {
      await widget.api.post(
        'doctor-verifications',
        token: widget.token,
        body: {
          'specialty': _specialty.text.trim(),
          'license_number': _license.text.trim(),
          'issuing_region': _region.text.trim(),
        },
      );
      if (mounted) _showMessage('Credentials submitted for review.');
      await _load();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  Future<void> _respond(String requestId, String decision) async {
    setState(() => _busyId = requestId);
    try {
      await widget.api.patch(
        'connections/requests/$requestId',
        token: widget.token,
        body: {'decision': decision},
      );
      if (mounted) _showMessage('Request $decision.');
      await _load();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _busyId = null);
    }
  }

  Future<void> _revoke(String connectionId) async {
    setState(() => _busyId = connectionId);
    try {
      await widget.api.delete('connections/$connectionId', token: widget.token);
      if (mounted) _showMessage('Connection revoked.');
      await _load();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _busyId = null);
    }
  }

  Future<void> _openChat(Map<String, dynamic> connection) async {
    await Navigator.of(context).push<void>(
      MaterialPageRoute<void>(
        builder: (_) => ChatScreen(
          api: widget.api,
          token: widget.token,
          connectionId: connection['id'] as String,
          peerName: connection['patient_name'] as String,
          userId: widget.user['id'] as String,
        ),
      ),
    );
  }

  Future<void> _openPatientRecords(Map<String, dynamic> connection) async {
    await Navigator.of(context).push<void>(
      MaterialPageRoute<void>(
        builder: (_) => DoctorMedicalRecordsScreen(
          api: widget.api,
          token: widget.token,
          connectionId: connection['id'] as String,
          patientName: connection['patient_name'] as String,
        ),
      ),
    );
  }

  Future<void> _openPrescriptions(Map<String, dynamic> connection) async {
    await Navigator.of(context).push<void>(
      MaterialPageRoute<void>(
        builder: (_) => DoctorPrescriptionsScreen(
          api: widget.api,
          token: widget.token,
          connectionId: connection['id'] as String,
          patientName: connection['patient_name'] as String,
        ),
      ),
    );
  }

  Future<void> _respondToAppointment(
    String appointmentId,
    String decision,
  ) async {
    setState(() => _busyId = appointmentId);
    try {
      await widget.api.patch(
        'appointments/$appointmentId',
        token: widget.token,
        body: {'decision': decision},
      );
      if (mounted) {
        _showMessage(
          decision == 'confirmed'
              ? 'Appointment confirmed.'
              : 'Appointment declined.',
        );
      }
      await _load();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _busyId = null);
    }
  }

  Future<void> _cancelAppointment(String appointmentId) async {
    setState(() => _busyId = appointmentId);
    try {
      await widget.api.delete(
        'appointments/$appointmentId',
        token: widget.token,
      );
      if (mounted) _showMessage('Appointment cancelled.');
      await _load();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _busyId = null);
    }
  }

  Future<void> _joinVideoCall(Map<String, dynamic> appointment) async {
    await Navigator.of(context).push<void>(
      MaterialPageRoute<void>(
        builder: (_) => VideoCallScreen(
          api: widget.api,
          token: widget.token,
          appointmentId: appointment['id'] as String,
          peerName: appointment['patient_name'] as String,
        ),
      ),
    );
  }

  void _showMessage(String message, {bool isError = false}) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(message),
        backgroundColor: isError ? Theme.of(context).colorScheme.error : null,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 4,
      initialIndex: widget.initialTab,
      child: Scaffold(
        appBar: _DashboardAppBar(
          user: widget.user,
          onRefresh: _loading ? null : _load,
          onSignOut: widget.onSignOut,
        ),
        bottomNavigationBar: const _DashboardTabs(
          tabs: [
            Tab(icon: Icon(Icons.verified_user_outlined), text: 'Verify'),
            Tab(icon: Icon(Icons.inbox_outlined), text: 'Requests'),
            Tab(icon: Icon(Icons.people_outline), text: 'Connected'),
            Tab(icon: Icon(Icons.calendar_month_outlined), text: 'Visits'),
          ],
        ),
        body: Column(
          children: [
            if (_error != null) _ErrorBanner(message: _error!, onRetry: _load),
            Expanded(
              child: _loading && _verification == null
                  ? const _LoadingState(message: 'Loading your practice')
                  : TabBarView(
                      children: [
                        _buildVerification(),
                        _buildRequests(),
                        _buildConnections(),
                        _buildAppointments(),
                      ],
                    ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildVerification() {
    final status = _verification?['status'] as String?;
    if (status == 'approved') {
      return ListView(
        padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
        children: [
          const _SectionHeading(
            title: 'Your credentials',
            subtitle: 'Your professional status at a glance',
          ),
          const SizedBox(height: 16),
          _StatusCard(
            icon: Icons.verified,
            title: 'Your doctor account is verified',
            subtitle:
                'Patients can now find you and request a care connection.',
          ),
          const SizedBox(height: 14),
          Card(
            child: ListTile(
              title: Text(_verification?['specialty'] as String? ?? ''),
              subtitle: const Text('Approved specialty'),
              leading: const Icon(Icons.medical_services_outlined),
            ),
          ),
        ],
      );
    }
    if (status == 'pending') {
      return ListView(
        padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
        children: [
          const _SectionHeading(
            title: 'Verification status',
            subtitle: 'We’ll update you after your details are reviewed',
          ),
          const SizedBox(height: 16),
          _StatusCard(
            icon: Icons.hourglass_top,
            title: 'Verification is pending',
            subtitle: 'An administrator will review your credentials before you can receive connection requests.',
          ),
          const SizedBox(height: 14),
          Card(
            child: Column(
              children: [
                ListTile(
                  title: Text(_verification?['specialty'] as String? ?? ''),
                  subtitle: const Text('Specialty'),
                ),
                ListTile(
                  title: Text(
                    _verification?['license_number'] as String? ?? '',
                  ),
                  subtitle: const Text('License number'),
                ),
                ListTile(
                  title: Text(
                    _verification?['issuing_region'] as String? ?? '',
                  ),
                  subtitle: const Text('Issuing region'),
                ),
              ],
            ),
          ),
        ],
      );
    }
    return ListView(
      padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
      children: [
        _SectionHeading(
          title: status == 'rejected'
              ? 'Update your credentials'
              : 'Verify your account',
          subtitle: 'Submit your professional details for review.',
        ),
        if (status == 'rejected' &&
            (_verification?['reviewer_note'] as String?) != null) ...[
          const SizedBox(height: 12),
          _Notice(
            message: 'Review note: ${_verification!['reviewer_note']}',
            isWarning: true,
          ),
        ],
        const SizedBox(height: 20),
        TextField(
          controller: _specialty,
          textCapitalization: TextCapitalization.words,
          decoration: const InputDecoration(
            labelText: 'Medical specialty',
            prefixIcon: Icon(Icons.medical_services_outlined),
          ),
        ),
        const SizedBox(height: 12),
        TextField(
          controller: _license,
          decoration: const InputDecoration(
            labelText: 'Professional license number',
            prefixIcon: Icon(Icons.badge_outlined),
          ),
        ),
        const SizedBox(height: 12),
        TextField(
          controller: _region,
          textCapitalization: TextCapitalization.words,
          decoration: const InputDecoration(
            labelText: 'Issuing region or jurisdiction',
            prefixIcon: Icon(Icons.location_on_outlined),
          ),
        ),
        const SizedBox(height: 18),
        FilledButton.icon(
          onPressed: _submitting ? null : _submitVerification,
          icon: _submitting
              ? SizedBox(
                  width: 18,
                  height: 18,
                  child: CircularProgressIndicator(
                    strokeWidth: 2,
                    color: Theme.of(context).colorScheme.onPrimary,
                  ),
                )
              : const Icon(Icons.send_outlined),
          label: Text(_submitting ? 'Submitting…' : 'Submit for review'),
        ),
        const SizedBox(height: 14),
        const Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(Icons.lock_outline, size: 16, color: Color(0xff718381)),
            SizedBox(width: 7),
            Expanded(
              child: Text(
                'Your license details are visible only to you and authorized administrators.',
                style: TextStyle(
                  color: Color(0xff718381),
                  fontSize: 12,
                  height: 1.4,
                ),
              ),
            ),
          ],
        ),
      ],
    );
  }

  Widget _buildRequests() {
    if (_verification?['status'] != 'approved') {
      return const Padding(
        padding: EdgeInsets.all(18),
        child: _EmptyCard(
          icon: Icons.lock_outline,
          title: 'Verification required',
          subtitle: 'Connection requests appear here after your credentials are approved.',
        ),
      );
    }
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
        children: [
          const _SectionHeading(
            title: 'Patient requests',
            subtitle: 'Review requests to connect with your practice',
          ),
          const SizedBox(height: 16),
          if (_requests.isEmpty)
            const _EmptyCard(
              icon: Icons.inbox_outlined,
              title: 'No pending requests',
              subtitle: 'New patient requests will appear here.',
            )
          else
            ..._requests.map(
              (request) => Card(
                margin: const EdgeInsets.only(bottom: 10),
                child: Padding(
                  padding: const EdgeInsets.all(15),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          const CircleAvatar(child: Icon(Icons.person_outline)),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Text(
                              request['patient_name'] as String,
                              style: const TextStyle(
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ),
                          Text(_dateLabel(request['requested_at'])),
                        ],
                      ),
                      const SizedBox(height: 14),
                      Row(
                        mainAxisAlignment: MainAxisAlignment.end,
                        children: [
                          TextButton(
                            onPressed: _busyId == request['id']
                                ? null
                                : () => _respond(
                                    request['id'] as String,
                                    'rejected',
                                  ),
                            child: const Text('Reject'),
                          ),
                          const SizedBox(width: 8),
                          FilledButton(
                            onPressed: _busyId == request['id']
                                ? null
                                : () => _respond(
                                    request['id'] as String,
                                    'accepted',
                                  ),
                            child: _ButtonLabel(
                              label: 'Accept',
                              busy: _busyId == request['id'],
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }

  Widget _buildConnections() {
    if (_verification?['status'] != 'approved') {
      return const Padding(
        padding: EdgeInsets.all(18),
        child: _EmptyCard(
          icon: Icons.lock_outline,
          title: 'Verification required',
          subtitle: 'Patient connections become available after approval.',
        ),
      );
    }
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
        children: [
          const _SectionHeading(
            title: 'Connected patients',
            subtitle: 'Patients currently connected to your care',
          ),
          const SizedBox(height: 16),
          if (_connections.isEmpty)
            const _EmptyCard(
              icon: Icons.link_off,
              title: 'No active connections',
              subtitle: 'Patients who accept your connection will appear here.',
            )
          else
            ..._connections.map(
              (connection) => Card(
                margin: const EdgeInsets.only(bottom: 10),
                child: Column(
                  children: [
                    ListTile(
                      leading: const CircleAvatar(
                        child: Icon(Icons.person_outline),
                      ),
                      title: Text(connection['patient_name'] as String),
                      subtitle: Text(
                        'Connected ${_dateLabel(connection['responded_at'])}',
                      ),
                      trailing: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          IconButton(
                            tooltip: 'Message patient',
                            onPressed: () => _openChat(connection),
                            icon: const Icon(Icons.chat_bubble_outline_rounded),
                          ),
                          IconButton(
                            tooltip: 'View patient records',
                            onPressed: () => _openPatientRecords(connection),
                            icon: const Icon(Icons.folder_open_outlined),
                          ),
                        ],
                      ),
                    ),
                    Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 12),
                      child: Row(
                        children: [
                          TextButton.icon(
                            onPressed: () => _openPrescriptions(connection),
                            icon: const Icon(Icons.medication_outlined),
                            label: const Text('Prescriptions'),
                          ),
                          const Spacer(),
                          TextButton(
                            onPressed: _busyId == connection['id']
                                ? null
                                : () => _revoke(connection['id'] as String),
                            child: Text(
                              _busyId == connection['id']
                                  ? 'Saving…'
                                  : 'Revoke',
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }

  Widget _buildAppointments() {
    if (_verification?['status'] != 'approved') {
      return const Padding(
        padding: EdgeInsets.all(18),
        child: _EmptyCard(
          icon: Icons.lock_outline,
          title: 'Verification required',
          subtitle: 'Appointments become available after your credentials are approved.',
        ),
      );
    }
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
        children: [
          const _SectionHeading(
            title: 'Appointments',
            subtitle: 'Review patient requests and manage scheduled visits',
          ),
          const SizedBox(height: 16),
          if (_appointments.isEmpty)
            const _EmptyCard(
              icon: Icons.calendar_month_outlined,
              title: 'No appointments yet',
              subtitle: 'Patient appointment requests will appear here.',
            )
          else
            ..._appointments.map(
              (appointment) => Card(
                margin: const EdgeInsets.only(bottom: 10),
                child: Column(
                  children: [
                    ListTile(
                      title: Text(appointment['patient_name'] as String),
                      subtitle: Text(
                        _appointmentTime(appointment['starts_at'] as String),
                      ),
                      leading: const CircleAvatar(
                        child: Icon(Icons.person_outline),
                      ),
                      trailing: _StatusChip(
                        status: appointment['status'] as String,
                      ),
                    ),
                    if (appointment['status'] == 'pending' ||
                        appointment['status'] == 'confirmed')
                      Padding(
                        padding: const EdgeInsets.only(
                          left: 12,
                          right: 12,
                          bottom: 8,
                        ),
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.end,
                          children: [
                            if (appointment['status'] == 'pending') ...[
                              TextButton(
                                onPressed: _busyId == appointment['id']
                                    ? null
                                    : () => _respondToAppointment(
                                        appointment['id'] as String,
                                        'declined',
                                      ),
                                child: const Text('Decline'),
                              ),
                              const SizedBox(width: 8),
                              FilledButton(
                                onPressed: _busyId == appointment['id']
                                    ? null
                                    : () => _respondToAppointment(
                                        appointment['id'] as String,
                                        'confirmed',
                                      ),
                                child: Text(
                                  _busyId == appointment['id']
                                      ? 'Saving…'
                                      : 'Confirm',
                                ),
                              ),
                            ] else ...[
                              FilledButton.icon(
                                onPressed: () => _joinVideoCall(appointment),
                                icon: const Icon(Icons.video_call_outlined),
                                label: const Text('Join video call'),
                              ),
                              const SizedBox(width: 8),
                              TextButton(
                                onPressed: _busyId == appointment['id']
                                    ? null
                                    : () => _cancelAppointment(
                                        appointment['id'] as String,
                                      ),
                                child: Text(
                                  _busyId == appointment['id']
                                      ? 'Saving…'
                                      : 'Cancel appointment',
                                ),
                              ),
                            ],
                          ],
                        ),
                      ),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class DoctorMedicalRecordsScreen extends StatefulWidget {
  const DoctorMedicalRecordsScreen({
    required this.api,
    required this.token,
    required this.connectionId,
    required this.patientName,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final String connectionId;
  final String patientName;

  @override
  State<DoctorMedicalRecordsScreen> createState() =>
      _DoctorMedicalRecordsScreenState();
}

class _DoctorMedicalRecordsScreenState
    extends State<DoctorMedicalRecordsScreen> {
  List<Map<String, dynamic>> _records = [];
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final result = await widget.api.get(
        'connections/${widget.connectionId}/medical-records',
        token: widget.token,
      );
      if (!mounted) return;
      setState(() {
        _records = (result as List)
            .map((item) => Map<String, dynamic>.from(item as Map))
            .toList();
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to load patient records.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text('${widget.patientName}’s records')),
    body: Column(
      children: [
        if (_error != null) _ErrorBanner(message: _error!, onRetry: _load),
        Expanded(
          child: _loading
              ? const _LoadingState(message: 'Loading patient records')
              : _records.isEmpty
              ? const Center(
                  child: Padding(
                    padding: EdgeInsets.all(24),
                    child: _EmptyCard(
                      icon: Icons.folder_open_outlined,
                      title: 'No records shared',
                      subtitle: 'This patient has not added any records yet.',
                    ),
                  ),
                )
              : ListView(
                  padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
                  children: [
                    const _SectionHeading(
                      title: 'Patient health records',
                      subtitle: 'Shared while this care connection is active',
                    ),
                    const SizedBox(height: 16),
                    ..._records.map(
                      (record) => _MedicalRecordCard(record: record),
                    ),
                  ],
                ),
        ),
      ],
    ),
  );
}

class DoctorPrescriptionsScreen extends StatefulWidget {
  const DoctorPrescriptionsScreen({
    required this.api,
    required this.token,
    required this.connectionId,
    required this.patientName,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final String connectionId;
  final String patientName;

  @override
  State<DoctorPrescriptionsScreen> createState() =>
      _DoctorPrescriptionsScreenState();
}

class _DoctorPrescriptionsScreenState extends State<DoctorPrescriptionsScreen> {
  List<Map<String, dynamic>> _prescriptions = [];
  bool _loading = true;
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    if (!mounted) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final result = await widget.api.get(
        'connections/${widget.connectionId}/prescriptions',
        token: widget.token,
      );
      if (!mounted) return;
      setState(() {
        _prescriptions = (result as List)
            .map((item) => Map<String, dynamic>.from(item as Map))
            .toList();
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to load prescriptions.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _addPrescription() async {
    final medication = TextEditingController();
    final dosage = TextEditingController();
    final route = TextEditingController();
    final frequency = TextEditingController();
    final instructions = TextEditingController();
    final formKey = GlobalKey<FormState>();
    var startDate = DateTime.now();
    DateTime? endDate;

    final payload = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, setDialogState) => AlertDialog(
          title: Text('Prescription for ${widget.patientName}'),
          content: SizedBox(
            width: 440,
            child: SingleChildScrollView(
              child: Form(
                key: formKey,
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    TextFormField(
                      controller: medication,
                      maxLength: 160,
                      decoration: const InputDecoration(
                        labelText: 'Medication name',
                      ),
                      validator: _requiredFormValue,
                    ),
                    TextFormField(
                      controller: dosage,
                      maxLength: 120,
                      decoration: const InputDecoration(
                        labelText: 'Dose / strength',
                      ),
                      validator: _requiredFormValue,
                    ),
                    TextFormField(
                      controller: route,
                      maxLength: 80,
                      decoration: const InputDecoration(labelText: 'Route'),
                      validator: _requiredFormValue,
                    ),
                    TextFormField(
                      controller: frequency,
                      maxLength: 120,
                      decoration: const InputDecoration(labelText: 'Frequency'),
                      validator: _requiredFormValue,
                    ),
                    const SizedBox(height: 8),
                    Align(
                      alignment: Alignment.centerLeft,
                      child: TextButton.icon(
                        onPressed: () async {
                          final picked = await showDatePicker(
                            context: dialogContext,
                            initialDate: startDate,
                            firstDate: DateTime(1900),
                            lastDate: DateTime(2100),
                          );
                          if (picked != null) {
                            setDialogState(() {
                              startDate = picked;
                              if (endDate != null &&
                                  endDate!.isBefore(startDate)) {
                                endDate = null;
                              }
                            });
                          }
                        },
                        icon: const Icon(Icons.calendar_today_outlined),
                        label: Text(
                          'Starts ${_dateLabel(startDate.toIso8601String())}',
                        ),
                      ),
                    ),
                    Align(
                      alignment: Alignment.centerLeft,
                      child: Wrap(
                        spacing: 8,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        children: [
                          TextButton.icon(
                            onPressed: () async {
                              final picked = await showDatePicker(
                                context: dialogContext,
                                initialDate: endDate ?? startDate,
                                firstDate: startDate,
                                lastDate: DateTime(2100),
                              );
                              if (picked != null) {
                                setDialogState(() => endDate = picked);
                              }
                            },
                            icon: const Icon(Icons.event_outlined),
                            label: Text(
                              endDate == null
                                  ? 'Set end date'
                                  : 'Ends ${_dateLabel(endDate!.toIso8601String())}',
                            ),
                          ),
                          if (endDate != null)
                            TextButton(
                              onPressed: () =>
                                  setDialogState(() => endDate = null),
                              child: const Text('Clear'),
                            ),
                        ],
                      ),
                    ),
                    TextFormField(
                      controller: instructions,
                      minLines: 2,
                      maxLines: 4,
                      maxLength: 2000,
                      decoration: const InputDecoration(
                        labelText: 'Instructions (optional)',
                        alignLabelWithHint: true,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () {
                if (!formKey.currentState!.validate()) return;
                String dateValue(DateTime date) =>
                    '${date.year.toString().padLeft(4, '0')}-${date.month.toString().padLeft(2, '0')}-${date.day.toString().padLeft(2, '0')}';
                Navigator.of(dialogContext).pop({
                  'medication_name': medication.text.trim(),
                  'dosage': dosage.text.trim(),
                  'route': route.text.trim(),
                  'frequency': frequency.text.trim(),
                  'start_date': dateValue(startDate),
                  'end_date': endDate == null ? null : dateValue(endDate!),
                  'instructions': instructions.text.trim().isEmpty
                      ? null
                      : instructions.text.trim(),
                });
              },
              child: const Text('Save prescription'),
            ),
          ],
        ),
      ),
    );
    medication.dispose();
    dosage.dispose();
    route.dispose();
    frequency.dispose();
    instructions.dispose();
    if (payload == null || !mounted) return;

    setState(() => _saving = true);
    try {
      await widget.api.post(
        'connections/${widget.connectionId}/prescriptions',
        token: widget.token,
        body: payload,
      );
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(const SnackBar(content: Text('Prescription saved.')));
      }
      await _load();
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to save this prescription.');
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text('${widget.patientName}’s medications')),
    body: Column(
      children: [
        if (_error != null) _ErrorBanner(message: _error!, onRetry: _load),
        Expanded(
          child: _loading
              ? const _LoadingState(message: 'Loading prescriptions')
              : RefreshIndicator(
                  onRefresh: _load,
                  child: ListView(
                    padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
                    children: [
                      const _SectionHeading(
                        title: 'Medication history',
                        subtitle:
                            'Prescriptions recorded for this active connection',
                      ),
                      const SizedBox(height: 10),
                      const Text(
                        'Enter the medication plan you have provided to the patient.',
                        style: TextStyle(color: Color(0xff687f89), height: 1.4),
                      ),
                      const SizedBox(height: 16),
                      FilledButton.icon(
                        onPressed: _saving ? null : _addPrescription,
                        icon: const Icon(Icons.add_rounded),
                        label: _ButtonLabel(
                          label: 'Add prescription',
                          busy: _saving,
                        ),
                      ),
                      const SizedBox(height: 16),
                      if (_prescriptions.isEmpty)
                        const _EmptyCard(
                          icon: Icons.medication_outlined,
                          title: 'No prescriptions yet',
                          subtitle:
                              'New medication instructions will appear here.',
                        )
                      else
                        ..._prescriptions.map(
                          (prescription) =>
                              _PrescriptionCard(prescription: prescription),
                        ),
                    ],
                  ),
                ),
        ),
      ],
    ),
  );
}

String? _requiredFormValue(String? value) =>
    value == null || value.trim().isEmpty ? 'Enter a value.' : null;

class ChatScreen extends StatefulWidget {
  const ChatScreen({
    required this.api,
    required this.token,
    required this.connectionId,
    required this.peerName,
    required this.userId,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final String connectionId;
  final String peerName;
  final String userId;

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final _composer = TextEditingController();
  final List<Map<String, dynamic>> _messages = [];
  Timer? _refreshTimer;
  bool _loading = true;
  bool _fetching = false;
  bool _sending = false;
  String? _error;

  String get _messagesPath => 'connections/${widget.connectionId}/messages';

  @override
  void initState() {
    super.initState();
    _loadMessages();
    _refreshTimer = Timer.periodic(
      const Duration(seconds: 5),
      (_) => _loadMessages(silent: true),
    );
  }

  @override
  void dispose() {
    _refreshTimer?.cancel();
    _composer.dispose();
    super.dispose();
  }

  Future<void> _loadMessages({bool silent = false}) async {
    if (_fetching) return;
    _fetching = true;
    if (!silent && mounted) {
      setState(() {
        _loading = true;
        _error = null;
      });
    }
    try {
      final result = await widget.api.get(
        _messagesPath,
        token: widget.token,
        query: const {'limit': 100},
      );
      if (!mounted) return;
      setState(() {
        _messages
          ..clear()
          ..addAll(
            (result as List).map(
              (item) => Map<String, dynamic>.from(item as Map),
            ),
          );
        _error = null;
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to load this conversation.');
    } finally {
      _fetching = false;
      if (mounted && _loading) setState(() => _loading = false);
    }
  }

  Future<void> _sendMessage() async {
    final body = _composer.text.trim();
    if (body.isEmpty || _sending) return;
    setState(() {
      _sending = true;
      _error = null;
    });
    try {
      await widget.api.post(
        _messagesPath,
        token: widget.token,
        body: {'body': body},
      );
      _composer.clear();
      await _loadMessages(silent: true);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to send this message.');
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            const CircleAvatar(
              radius: 18,
              backgroundColor: Color(0xffe3f2ef),
              foregroundColor: Color(0xff087e78),
              child: Icon(Icons.person_outline_rounded, size: 20),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    widget.peerName,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const Text(
                    'Secure care conversation',
                    style: TextStyle(
                      color: Color(0xff687f89),
                      fontSize: 11,
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
        actions: [
          IconButton.filledTonal(
            tooltip: 'Refresh messages',
            onPressed: () => _loadMessages(),
            icon: const Icon(Icons.refresh_rounded),
            style: IconButton.styleFrom(
              backgroundColor: const Color(0xffe6f2f0),
              foregroundColor: colors.primary,
            ),
          ),
          const SizedBox(width: 8),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            if (_error != null)
              _ErrorBanner(message: _error!, onRetry: _loadMessages),
            Expanded(
              child: _loading
                  ? const _LoadingState(message: 'Loading conversation')
                  : _messages.isEmpty
                  ? const Center(
                      child: Padding(
                        padding: EdgeInsets.all(24),
                        child: _EmptyCard(
                          icon: Icons.forum_outlined,
                          title: 'Start a conversation',
                          subtitle: 'Send a secure message to keep your care team connected.',
                        ),
                      ),
                    )
                  : ListView.builder(
                      reverse: true,
                      padding: const EdgeInsets.fromLTRB(16, 16, 16, 12),
                      itemCount: _messages.length,
                      itemBuilder: (context, index) {
                        final message = _messages[_messages.length - index - 1];
                        final isMine = message['sender_id'] == widget.userId;
                        return _ChatMessageBubble(
                          body: message['body'] as String? ?? '',
                          sender: isMine
                              ? 'You'
                              : message['sender_name'] as String? ??
                                    widget.peerName,
                          time: _chatTime(message['created_at']),
                          isMine: isMine,
                          primary: colors.primary,
                        );
                      },
                    ),
            ),
            Container(
              padding: const EdgeInsets.fromLTRB(12, 10, 12, 8),
              decoration: BoxDecoration(
                color: Colors.white,
                border: Border(top: BorderSide(color: colors.outlineVariant)),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Expanded(
                    child: TextField(
                      controller: _composer,
                      minLines: 1,
                      maxLines: 4,
                      maxLength: 4000,
                      textCapitalization: TextCapitalization.sentences,
                      decoration: const InputDecoration(
                        hintText: 'Write a message',
                        counterText: '',
                        contentPadding: EdgeInsets.symmetric(
                          horizontal: 16,
                          vertical: 12,
                        ),
                      ),
                      onSubmitted: (_) => _sendMessage(),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Padding(
                    padding: const EdgeInsets.only(bottom: 4),
                    child: IconButton.filled(
                      tooltip: 'Send message',
                      onPressed: _sending ? null : _sendMessage,
                      icon: _sending
                          ? const SizedBox(
                              width: 18,
                              height: 18,
                              child: CircularProgressIndicator(
                                strokeWidth: 2,
                                color: Colors.white,
                              ),
                            )
                          : const Icon(Icons.send_rounded),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _ChatMessageBubble extends StatelessWidget {
  const _ChatMessageBubble({
    required this.body,
    required this.sender,
    required this.time,
    required this.isMine,
    required this.primary,
  });

  final String body;
  final String sender;
  final String time;
  final bool isMine;
  final Color primary;

  @override
  Widget build(BuildContext context) {
    final color = isMine ? primary : Colors.white;
    final textColor = isMine ? Colors.white : const Color(0xff173b52);
    return Align(
      alignment: isMine ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        constraints: BoxConstraints(
          maxWidth: MediaQuery.sizeOf(context).width * .78,
        ),
        margin: const EdgeInsets.only(bottom: 10),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        decoration: BoxDecoration(
          color: color,
          borderRadius: BorderRadius.only(
            topLeft: const Radius.circular(18),
            topRight: const Radius.circular(18),
            bottomLeft: Radius.circular(isMine ? 18 : 4),
            bottomRight: Radius.circular(isMine ? 4 : 18),
          ),
          border: isMine ? null : Border.all(color: const Color(0xffdce7e9)),
          boxShadow: [
            BoxShadow(
              color: const Color(0xff173b52).withValues(alpha: .06),
              blurRadius: 8,
              offset: const Offset(0, 3),
            ),
          ],
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              sender,
              style: TextStyle(
                color: textColor.withValues(alpha: .78),
                fontSize: 11,
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 3),
            Text(body, style: TextStyle(color: textColor, height: 1.35)),
            const SizedBox(height: 4),
            Align(
              alignment: Alignment.bottomRight,
              child: Text(
                time,
                style: TextStyle(
                  color: textColor.withValues(alpha: .72),
                  fontSize: 10,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

String _chatTime(dynamic value) {
  if (value is! String) return '';
  final parsed = DateTime.tryParse(value)?.toLocal();
  if (parsed == null) return '';
  final hour = parsed.hour.toString().padLeft(2, '0');
  final minute = parsed.minute.toString().padLeft(2, '0');
  return '$hour:$minute';
}

class _BrandMark extends StatelessWidget {
  const _BrandMark({this.size = 42});

  final double size;

  @override
  Widget build(BuildContext context) => ClipRRect(
    borderRadius: BorderRadius.circular(size * .30),
    child: Image.asset(
      'assets/branding/medconnect_app_icon.png',
      width: size,
      height: size,
      fit: BoxFit.cover,
      semanticLabel: 'MEDCONNECT X icon',
    ),
  );
}

class _DashboardAppBar extends StatelessWidget implements PreferredSizeWidget {
  const _DashboardAppBar({
    required this.user,
    required this.onRefresh,
    required this.onSignOut,
  });

  final Map<String, dynamic> user;
  final VoidCallback? onRefresh;
  final VoidCallback onSignOut;

  @override
  Size get preferredSize => const Size.fromHeight(68);

  @override
  Widget build(BuildContext context) {
    final name = user['full_name'] as String? ?? 'there';
    return AppBar(
      titleSpacing: 18,
      title: Row(
        children: [
          const _BrandMark(size: 42),
          const SizedBox(width: 11),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                const Text(
                  'MEDCONNECT X',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w800,
                    letterSpacing: .3,
                  ),
                ),
                Text(
                  'Welcome, $name',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    fontSize: 12,
                    color: Color(0xff687f89),
                    fontWeight: FontWeight.w500,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
      actions: [
        IconButton.filledTonal(
          tooltip: 'Refresh',
          onPressed: onRefresh,
          icon: const Icon(Icons.refresh_rounded),
          style: IconButton.styleFrom(
            backgroundColor: const Color(0xffe6f2f0),
            foregroundColor: Theme.of(context).colorScheme.primary,
          ),
        ),
        IconButton.filledTonal(
          tooltip: 'Sign out',
          onPressed: onSignOut,
          icon: const Icon(Icons.logout_rounded),
          style: IconButton.styleFrom(
            backgroundColor: const Color(0xffe6f2f0),
            foregroundColor: Theme.of(context).colorScheme.secondary,
          ),
        ),
        const SizedBox(width: 10),
      ],
    );
  }
}

class _DashboardTabs extends StatelessWidget {
  const _DashboardTabs({required this.tabs});

  final List<Widget> tabs;

  @override
  Widget build(BuildContext context) => SafeArea(
    top: false,
    child: Container(
      decoration: const BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.vertical(top: Radius.circular(22)),
        border: Border(top: BorderSide(color: Color(0xffe3ecee))),
        boxShadow: [
          BoxShadow(
            color: Color(0x10173b52),
            blurRadius: 16,
            offset: Offset(0, -5),
          ),
        ],
      ),
      child: TabBar(
        tabs: tabs,
        indicatorSize: TabBarIndicatorSize.tab,
        splashBorderRadius: BorderRadius.circular(14),
        padding: const EdgeInsets.fromLTRB(6, 6, 6, 4),
        labelPadding: const EdgeInsets.symmetric(horizontal: 3, vertical: 7),
        labelColor: Theme.of(context).colorScheme.primary,
        unselectedLabelColor: const Color(0xff71858d),
        labelStyle: const TextStyle(
          fontSize: 10.5,
          fontWeight: FontWeight.w700,
        ),
        unselectedLabelStyle: const TextStyle(
          fontSize: 10.5,
          fontWeight: FontWeight.w600,
        ),
      ),
    ),
  );
}

class _IntroPanel extends StatelessWidget {
  const _IntroPanel({
    required this.icon,
    required this.eyebrow,
    required this.title,
    required this.subtitle,
  });

  final IconData icon;
  final String eyebrow;
  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(20),
    decoration: BoxDecoration(
      gradient: const LinearGradient(
        colors: [Color(0xff087e78), Color(0xff116b70)],
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
      ),
      borderRadius: BorderRadius.circular(24),
      boxShadow: [
        BoxShadow(
          color: const Color(0xff173b52).withValues(alpha: .10),
          blurRadius: 20,
          offset: const Offset(0, 8),
        ),
      ],
    ),
    child: Row(
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                eyebrow,
                style: const TextStyle(
                  color: Color(0xffb9e4dc),
                  fontSize: 10,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 1.1,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                title,
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 21,
                  height: 1.15,
                  fontWeight: FontWeight.w800,
                  letterSpacing: -.3,
                ),
              ),
              const SizedBox(height: 7),
              Text(
                subtitle,
                style: const TextStyle(
                  color: Color(0xffe0f1ee),
                  fontSize: 12,
                  height: 1.4,
                ),
              ),
            ],
          ),
        ),
        const SizedBox(width: 12),
        Container(
          width: 54,
          height: 54,
          decoration: BoxDecoration(
            color: Colors.white.withValues(alpha: .14),
            borderRadius: BorderRadius.circular(18),
          ),
          child: Icon(icon, color: Colors.white, size: 30),
        ),
      ],
    ),
  );
}

class _SectionHeading extends StatelessWidget {
  const _SectionHeading({required this.title, required this.subtitle});

  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Text(
        title,
        style: Theme.of(context).textTheme.titleLarge?.copyWith(
          color: const Color(0xff173b52),
          fontWeight: FontWeight.w800,
          letterSpacing: -.3,
        ),
      ),
      const SizedBox(height: 3),
      Text(
        subtitle,
        style: TextStyle(color: Colors.blueGrey.shade600, fontSize: 13),
      ),
    ],
  );
}

class _VerifiedLabel extends StatelessWidget {
  const _VerifiedLabel();

  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      Icon(
        Icons.verified_rounded,
        size: 14,
        color: Theme.of(context).colorScheme.primary,
      ),
      const SizedBox(width: 4),
      Text(
        'Verified doctor',
        style: TextStyle(
          color: Theme.of(context).colorScheme.primary,
          fontSize: 11,
          fontWeight: FontWeight.w700,
        ),
      ),
    ],
  );
}

class _StatusChip extends StatelessWidget {
  const _StatusChip({required this.status});
  final String status;

  @override
  Widget build(BuildContext context) {
    final color = switch (status.toLowerCase()) {
      'accepted' || 'confirmed' => const Color(0xff247453),
      'rejected' || 'declined' => const Color(0xffa13c38),
      'revoked' || 'cancelled' => Colors.blueGrey,
      _ => const Color(0xff956517),
    };
    final label = switch (status.toLowerCase()) {
      'pending' => 'Pending',
      'accepted' => 'Accepted',
      'rejected' => 'Rejected',
      'revoked' => 'Revoked',
      'confirmed' => 'Confirmed',
      'declined' => 'Declined',
      'cancelled' => 'Cancelled',
      _ =>
        status.isEmpty
            ? 'Unknown'
            : '${status[0].toUpperCase()}${status.substring(1)}',
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 7),
      decoration: BoxDecoration(
        color: color.withValues(alpha: .1),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(
        label,
        style: TextStyle(
          color: color,
          fontSize: 11,
          fontWeight: FontWeight.w800,
        ),
      ),
    );
  }
}

class _EmptyCard extends StatelessWidget {
  const _EmptyCard({
    required this.icon,
    required this.title,
    required this.subtitle,
  });
  final IconData icon;
  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) => Card(
    child: Padding(
      padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 28),
      child: Column(
        children: [
          Container(
            width: 56,
            height: 56,
            decoration: BoxDecoration(
              color: const Color(0xffe9f5f2),
              borderRadius: BorderRadius.circular(20),
            ),
            child: Icon(
              icon,
              size: 29,
              color: Theme.of(context).colorScheme.primary,
            ),
          ),
          const SizedBox(height: 14),
          Text(
            title,
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.titleSmall,
          ),
          const SizedBox(height: 5),
          Text(
            subtitle,
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.bodyMedium
                ?.copyWith(color: Colors.blueGrey.shade600),
          ),
        ],
      ),
    ),
  );
}

class _StatusCard extends StatelessWidget {
  const _StatusCard({
    required this.icon,
    required this.title,
    required this.subtitle,
  });
  final IconData icon;
  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) => Card(
    color: const Color(0xffe9f6f3),
    shape: RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(20),
      side: const BorderSide(color: Color(0xffd5ebe5)),
    ),
    child: Padding(
      padding: const EdgeInsets.all(20),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 42,
            height: 42,
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(14),
            ),
            child: Icon(icon, color: Theme.of(context).colorScheme.primary),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: const TextStyle(
                    fontWeight: FontWeight.w800,
                    fontSize: 15,
                  ),
                ),
                const SizedBox(height: 6),
                Text(subtitle, style: const TextStyle(height: 1.4)),
              ],
            ),
          ),
        ],
      ),
    ),
  );
}

class _MedicalRecordCard extends StatelessWidget {
  const _MedicalRecordCard({required this.record});

  final Map<String, dynamic> record;

  @override
  Widget build(BuildContext context) {
    final notes = record['notes'] as String?;
    final category = _recordCategoryLabel(record['category']);
    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              width: 44,
              height: 44,
              decoration: BoxDecoration(
                color: const Color(0xffe8f4f1),
                borderRadius: BorderRadius.circular(15),
              ),
              child: const Icon(
                Icons.description_outlined,
                color: Color(0xff087e78),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    record['title'] as String,
                    style: Theme.of(context).textTheme.titleSmall,
                  ),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    runSpacing: 6,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 9,
                          vertical: 5,
                        ),
                        decoration: BoxDecoration(
                          color: const Color(0xffe8f4f1),
                          borderRadius: BorderRadius.circular(20),
                        ),
                        child: Text(
                          category,
                          style: const TextStyle(
                            color: Color(0xff087e78),
                            fontSize: 11,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                      Text(
                        _dateLabel(record['recorded_on']),
                        style: Theme.of(context).textTheme.bodySmall,
                      ),
                    ],
                  ),
                  if (notes?.isNotEmpty ?? false) ...[
                    const SizedBox(height: 10),
                    Text(
                      notes!,
                      style: Theme.of(context).textTheme.bodyMedium
                          ?.copyWith(color: const Color(0xff526f7b)),
                    ),
                  ],
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _PrescriptionCard extends StatelessWidget {
  const _PrescriptionCard({required this.prescription});

  final Map<String, dynamic> prescription;

  @override
  Widget build(BuildContext context) {
    final endDate = prescription['end_date'] as String?;
    final instructions = prescription['instructions'] as String?;
    final prescribedBy = prescription['doctor_name'] as String?;
    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              width: 44,
              height: 44,
              decoration: BoxDecoration(
                color: const Color(0xffe8f4f1),
                borderRadius: BorderRadius.circular(15),
              ),
              child: const Icon(
                Icons.medication_outlined,
                color: Color(0xff087e78),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    prescription['medication_name'] as String? ?? 'Medication',
                    style: Theme.of(context).textTheme.titleSmall,
                  ),
                  const SizedBox(height: 8),
                  Text(
                    '${prescription['dosage']} · ${prescription['route']} · ${prescription['frequency']}',
                    style: const TextStyle(
                      color: Color(0xff526f7b),
                      height: 1.4,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'From ${_dateLabel(prescription['start_date'])}'
                    '${endDate == null ? '' : ' to ${_dateLabel(endDate)}'}',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                  if (prescribedBy != null) ...[
                    const SizedBox(height: 4),
                    Text(
                      'Prescribed by $prescribedBy',
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ],
                  if (instructions?.isNotEmpty ?? false) ...[
                    const SizedBox(height: 10),
                    Text(
                      instructions!,
                      style: Theme.of(context).textTheme.bodyMedium
                          ?.copyWith(color: const Color(0xff526f7b)),
                    ),
                  ],
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _ErrorBanner extends StatelessWidget {
  const _ErrorBanner({required this.message, required this.onRetry});
  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.fromLTRB(16, 8, 16, 4),
      padding: const EdgeInsets.fromLTRB(14, 10, 8, 10),
      decoration: BoxDecoration(
        color: colors.errorContainer,
        borderRadius: BorderRadius.circular(16),
      ),
      child: Row(
        children: [
          Icon(Icons.error_outline_rounded, color: colors.onErrorContainer),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              message,
              style: TextStyle(color: colors.onErrorContainer, height: 1.3),
            ),
          ),
          TextButton(
            onPressed: onRetry,
            style: TextButton.styleFrom(
              foregroundColor: colors.onErrorContainer,
            ),
            child: const Text('Retry'),
          ),
        ],
      ),
    );
  }
}

class _LoadingState extends StatelessWidget {
  const _LoadingState({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) => Center(
    child: Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        const SizedBox(
          width: 30,
          height: 30,
          child: CircularProgressIndicator(strokeWidth: 2.5),
        ),
        const SizedBox(height: 14),
        Text(
          message,
          style: TextStyle(
            color: Theme.of(context).colorScheme.secondary,
            fontWeight: FontWeight.w600,
          ),
        ),
      ],
    ),
  );
}

class _ButtonLabel extends StatelessWidget {
  const _ButtonLabel({required this.label, required this.busy, this.color});

  final String label;
  final bool busy;
  final Color? color;

  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    mainAxisAlignment: MainAxisAlignment.center,
    children: [
      if (busy) ...[
        SizedBox(
          width: 16,
          height: 16,
          child: CircularProgressIndicator(
            strokeWidth: 2,
            color: color ?? Theme.of(context).colorScheme.onPrimary,
          ),
        ),
        const SizedBox(width: 9),
      ],
      Text(busy ? 'Please wait…' : label),
    ],
  );
}

class _Notice extends StatelessWidget {
  const _Notice({
    required this.message,
    this.isError = false,
    this.isWarning = false,
  });
  final String message;
  final bool isError;
  final bool isWarning;

  @override
  Widget build(BuildContext context) {
    final foreground = isError
        ? Theme.of(context).colorScheme.error
        : isWarning
        ? const Color(0xff815b18)
        : const Color(0xff31514f);
    final background = isError
        ? Theme.of(context).colorScheme.errorContainer
        : isWarning
        ? const Color(0xfffff4dd)
        : const Color(0xffe9f6f3);
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(14),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(
            isError
                ? Icons.error_outline
                : isWarning
                ? Icons.info_outline
                : Icons.check_circle_outline,
            size: 19,
            color: foreground,
          ),
          const SizedBox(width: 9),
          Expanded(
            child: Text(
              message,
              style: TextStyle(
                color: foreground,
                height: 1.4,
                fontWeight: FontWeight.w500,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

bool _requestCanBeWithdrawn(String status) => status == 'pending';

String _dateLabel(dynamic value) {
  if (value is! String) return 'recently';
  final date = DateTime.tryParse(value)?.toLocal();
  if (date == null) return 'recently';
  return '${date.day}/${date.month}/${date.year}';
}

String _recordCategoryLabel(dynamic value) => switch (value) {
  'visit_summary' => 'Visit summary',
  'lab_result' => 'Lab result',
  'prescription' => 'Prescription',
  'imaging' => 'Imaging',
  _ => 'Other',
};

String _appointmentTime(String value) {
  final date = DateTime.tryParse(value)?.toLocal();
  if (date == null) return 'Time unavailable';
  final day = date.day.toString().padLeft(2, '0');
  final month = date.month.toString().padLeft(2, '0');
  final hour = date.hour.toString().padLeft(2, '0');
  final minute = date.minute.toString().padLeft(2, '0');
  return '$day/$month/${date.year} · $hour:$minute';
}

String _firstCharacter(String value) =>
    value.isEmpty ? 'D' : String.fromCharCode(value.runes.first).toUpperCase();
