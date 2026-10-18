import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/material.dart';

import 'firebase_options.dart';
import 'services/firebase_messaging_service.dart';
import 'services/medconnect_api.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp(
    options: DefaultFirebaseOptions.currentPlatform,
  );
  runApp(const MedConnectApp());
}

class MedConnectApp extends StatefulWidget {
  const MedConnectApp({super.key});

  @override
  State<MedConnectApp> createState() => _MedConnectAppState();
}

class _MedConnectAppState extends State<MedConnectApp> {
  final _api = MedConnectApi();
  final _notifications = FirebaseMessagingService();
  final _messengerKey = GlobalKey<ScaffoldMessengerState>();
  StreamSubscription<RemoteMessage>? _foregroundMessages;
  String? _token;
  Map<String, dynamic>? _user;

  @override
  void initState() {
    super.initState();
    _foregroundMessages = FirebaseMessaging.onMessage.listen((message) {
      final notification = message.notification;
      final text = notification?.body ?? notification?.title;
      if (text != null) {
        _messengerKey.currentState?.showSnackBar(SnackBar(content: Text(text)));
      }
    });
  }

  @override
  void dispose() {
    unawaited(_foregroundMessages?.cancel());
    super.dispose();
  }

  void _signIn(String token, Map<String, dynamic> user) {
    setState(() {
      _token = token;
      _user = user;
    });
    unawaited(_notifications.registerDevice(api: _api, accessToken: token));
  }

  void _signOut() {
    final token = _token;
    if (token != null) {
      unawaited(_notifications.unregisterDevice(api: _api, accessToken: token));
    }
    setState(() {
      _token = null;
      _user = null;
    });
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      scaffoldMessengerKey: _messengerKey,
      title: 'MEDCONNECT X',
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xff087e78)),
        useMaterial3: true,
        scaffoldBackgroundColor: const Color(0xfff5f8f7),
        inputDecorationTheme: InputDecorationTheme(
          filled: true,
          fillColor: Colors.white,
          border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
          enabledBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(12),
            borderSide: const BorderSide(color: Color(0xffdce6e3)),
          ),
        ),
      ),
      home: _token == null || _user == null
          ? AuthScreen(api: _api, onAuthenticated: _signIn)
          : _user!['role'] == 'doctor'
              ? DoctorDashboard(api: _api, token: _token!, user: _user!, onSignOut: _signOut)
              : PatientDashboard(api: _api, token: _token!, user: _user!, onSignOut: _signOut),
    );
  }
}

class AuthScreen extends StatefulWidget {
  const AuthScreen({required this.api, required this.onAuthenticated, super.key});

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
          ? await widget.api.post('register', body: {
              'email': _email.text.trim(),
              'password': _password.text,
              'full_name': _name.text.trim(),
              'role': _role,
            })
          : await widget.api.post('login', body: {
              'email': _email.text.trim(),
              'password': _password.text,
            });
      final response = Map<String, dynamic>.from(result as Map);
      final user = Map<String, dynamic>.from(response['user'] as Map);
      if (user['role'] == 'admin') {
        throw const ApiException('Use the MEDCONNECT X Admin dashboard to review credentials.');
      }
      widget.onAuthenticated(response['access_token'] as String, user);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Something went wrong. Please try again.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Card(
                elevation: 0,
                color: Colors.white,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(24),
                  side: const BorderSide(color: Color(0xffe1eae7)),
                ),
                child: Padding(
                  padding: const EdgeInsets.all(28),
                  child: Form(
                    key: _formKey,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        CircleAvatar(
                          radius: 27,
                          backgroundColor: colors.primary,
                          child: const Text('M', style: TextStyle(color: Colors.white, fontSize: 24, fontWeight: FontWeight.w800)),
                        ),
                        const SizedBox(height: 22),
                        Text(_register ? 'Create your account' : 'Welcome back', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                        const SizedBox(height: 7),
                        Text('Secure care coordination for patients and doctors.', style: TextStyle(color: Colors.blueGrey.shade600)),
                        const SizedBox(height: 24),
                        if (_register) ...[
                          TextFormField(
                            controller: _name,
                            decoration: const InputDecoration(labelText: 'Full name'),
                            textCapitalization: TextCapitalization.words,
                            validator: (value) => value == null || value.trim().isEmpty ? 'Enter your name.' : null,
                          ),
                          const SizedBox(height: 14),
                          DropdownButtonFormField<String>(
                            value: _role,
                            decoration: const InputDecoration(labelText: 'I am a'),
                            items: const [
                              DropdownMenuItem(value: 'patient', child: Text('Patient')),
                              DropdownMenuItem(value: 'doctor', child: Text('Doctor')),
                            ],
                            onChanged: (value) => setState(() => _role = value ?? 'patient'),
                          ),
                          const SizedBox(height: 14),
                        ],
                        TextFormField(
                          controller: _email,
                          decoration: const InputDecoration(labelText: 'Email address'),
                          keyboardType: TextInputType.emailAddress,
                          autocorrect: false,
                          validator: (value) => value == null || !value.contains('@') ? 'Enter a valid email.' : null,
                        ),
                        const SizedBox(height: 14),
                        TextFormField(
                          controller: _password,
                          decoration: const InputDecoration(labelText: 'Password'),
                          obscureText: true,
                          validator: (value) => value == null || value.length < 8 ? 'Use at least 8 characters.' : null,
                        ),
                        if (_error != null) ...[
                          const SizedBox(height: 14),
                          Text(_error!, style: TextStyle(color: colors.error)),
                        ],
                        const SizedBox(height: 20),
                        FilledButton(
                          onPressed: _busy ? null : _submit,
                          child: Padding(
                            padding: const EdgeInsets.symmetric(vertical: 12),
                            child: Text(_busy ? 'Please wait…' : _register ? 'Create account' : 'Sign in'),
                          ),
                        ),
                        TextButton(
                          onPressed: _busy ? null : () => setState(() { _register = !_register; _error = null; }),
                          child: Text(_register ? 'Already have an account? Sign in' : 'New to MEDCONNECT X? Create an account'),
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
  const PatientDashboard({required this.api, required this.token, required this.user, required this.onSignOut, super.key});

  final MedConnectApi api;
  final String token;
  final Map<String, dynamic> user;
  final VoidCallback onSignOut;

  @override
  State<PatientDashboard> createState() => _PatientDashboardState();
}

class _PatientDashboardState extends State<PatientDashboard> {
  final _search = TextEditingController();
  List<Map<String, dynamic>> _doctors = [];
  List<Map<String, dynamic>> _requests = [];
  List<Map<String, dynamic>> _connections = [];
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

  List<Map<String, dynamic>> _asRecords(dynamic value) =>
      (value as List).map((item) => Map<String, dynamic>.from(item as Map)).toList();

  Future<void> _load() async {
    if (!mounted) return;
    setState(() { _loading = true; _error = null; });
    try {
      final query = _search.text.trim();
      final results = await Future.wait([
        widget.api.get('doctors', token: widget.token, query: query.isEmpty ? null : {'query': query}),
        widget.api.get('connections/requests/outgoing', token: widget.token),
        widget.api.get('connections', token: widget.token),
      ]);
      if (!mounted) return;
      setState(() {
        _doctors = _asRecords(results[0]);
        _requests = _asRecords(results[1]);
        _connections = _asRecords(results[2]);
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to load your care dashboard.');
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
      await widget.api.post('connections/requests', token: widget.token, body: {'doctor_id': doctorId});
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

  void _showMessage(String message, {bool isError = false}) {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      content: Text(message),
      backgroundColor: isError ? Theme.of(context).colorScheme.error : null,
    ));
  }

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 3,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('MEDCONNECT X'),
          actions: [
            IconButton(tooltip: 'Refresh', onPressed: _loading ? null : _load, icon: const Icon(Icons.refresh)),
            IconButton(tooltip: 'Sign out', onPressed: widget.onSignOut, icon: const Icon(Icons.logout)),
          ],
          bottom: const TabBar(tabs: [Tab(text: 'Find doctors'), Tab(text: 'Requests'), Tab(text: 'Connected')]),
        ),
        body: Column(
          children: [
            if (_error != null) _ErrorBanner(message: _error!, onRetry: _load),
            Expanded(
              child: _loading && _doctors.isEmpty
                  ? const Center(child: CircularProgressIndicator())
                  : TabBarView(children: [
                      _buildDirectory(),
                      _buildRequests(),
                      _buildConnections(),
                    ]),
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
        padding: const EdgeInsets.all(16),
        children: [
          Text('Find a doctor', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
          const SizedBox(height: 4),
          const Text('Only doctors with approved credentials appear here.'),
          const SizedBox(height: 16),
          TextField(
            controller: _search,
            textInputAction: TextInputAction.search,
            onSubmitted: (_) => _load(),
            decoration: InputDecoration(
              hintText: 'Search by doctor name',
              prefixIcon: const Icon(Icons.search),
              suffixIcon: IconButton(tooltip: 'Search', onPressed: _load, icon: const Icon(Icons.arrow_forward)),
            ),
          ),
          const SizedBox(height: 14),
          if (_doctors.isEmpty)
            const _EmptyCard(icon: Icons.medical_services_outlined, title: 'No doctors found', subtitle: 'Try another name or check back later.')
          else
            ..._doctors.map((doctor) {
              final id = doctor['doctor_id'] as String;
              final status = latest[id]?['status'] as String?;
              final hasActive = status == 'pending' || status == 'accepted';
              return Card(
                margin: const EdgeInsets.only(bottom: 10),
                child: ListTile(
                  contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                  leading: CircleAvatar(child: Text(_firstCharacter(doctor['name'] as String))),
                  title: Text(doctor['name'] as String, style: const TextStyle(fontWeight: FontWeight.w700)),
                  subtitle: Text('${doctor['specialty']} · Verified doctor'),
                  trailing: hasActive
                      ? _StatusChip(status: status!)
                      : FilledButton.tonal(
                          onPressed: _busyId == id ? null : () => _requestConnection(id),
                          child: Text(_busyId == id ? 'Sending…' : status == null ? 'Request' : 'Request again'),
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
          padding: const EdgeInsets.all(16),
          children: [
            Text('Your requests', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
            const SizedBox(height: 12),
            if (_requests.isEmpty)
              const _EmptyCard(icon: Icons.outgoing_mail, title: 'No requests yet', subtitle: 'Find a verified doctor to start a connection.')
            else
              ..._requests.map((request) => Card(
                    margin: const EdgeInsets.only(bottom: 10),
                    child: ListTile(
                      title: Text(request['doctor_name'] as String),
                      subtitle: Text('${request['specialty']} · Sent ${_dateLabel(request['requested_at'])}'),
                      leading: const CircleAvatar(child: Icon(Icons.person_outline)),
                      trailing: _requestCanBeRevoked(request['status'] as String)
                          ? TextButton(
                              onPressed: _busyId == request['id'] ? null : () => _revoke(request['id'] as String),
                              child: Text(_busyId == request['id'] ? 'Saving…' : 'Withdraw'),
                            )
                          : _StatusChip(status: request['status'] as String),
                    ),
                  )),
          ],
        ),
      );

  Widget _buildConnections() => RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text('Connected doctors', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
            const SizedBox(height: 12),
            if (_connections.isEmpty)
              const _EmptyCard(icon: Icons.link_off, title: 'No active connections', subtitle: 'Accepted doctor connections will appear here.')
            else
              ..._connections.map((connection) => Card(
                    margin: const EdgeInsets.only(bottom: 10),
                    child: ListTile(
                      title: Text(connection['doctor_name'] as String),
                      subtitle: Text(connection['specialty'] as String),
                      leading: const CircleAvatar(child: Icon(Icons.verified_user_outlined)),
                      trailing: TextButton(
                        onPressed: _busyId == connection['id'] ? null : () => _revoke(connection['id'] as String),
                        child: Text(_busyId == connection['id'] ? 'Saving…' : 'Revoke'),
                      ),
                    ),
                  )),
          ],
        ),
      );
}

class DoctorDashboard extends StatefulWidget {
  const DoctorDashboard({required this.api, required this.token, required this.user, required this.onSignOut, super.key});

  final MedConnectApi api;
  final String token;
  final Map<String, dynamic> user;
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

  List<Map<String, dynamic>> _asRecords(dynamic value) =>
      (value as List).map((item) => Map<String, dynamic>.from(item as Map)).toList();

  Future<void> _load() async {
    if (!mounted) return;
    setState(() { _loading = true; _error = null; });
    try {
      Map<String, dynamic>? verification;
      try {
        final result = await widget.api.get('doctor-verifications/me', token: widget.token);
        verification = Map<String, dynamic>.from(result as Map);
      } on ApiException catch (error) {
        if (error.statusCode != 404) rethrow;
      }
      List<Map<String, dynamic>> requests = [];
      List<Map<String, dynamic>> connections = [];
      if (verification?['status'] == 'approved') {
        final results = await Future.wait([
          widget.api.get('connections/requests/incoming', token: widget.token),
          widget.api.get('connections', token: widget.token),
        ]);
        requests = _asRecords(results[0]);
        connections = _asRecords(results[1]);
      }
      if (!mounted) return;
      setState(() {
        _verification = verification;
        _requests = requests;
        _connections = connections;
      });
      if (verification != null && _specialty.text.isEmpty) {
        _specialty.text = verification['specialty'] as String? ?? '';
        _license.text = verification['license_number'] as String? ?? '';
        _region.text = verification['issuing_region'] as String? ?? '';
      }
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to load your doctor dashboard.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _submitVerification() async {
    if (_specialty.text.trim().isEmpty || _license.text.trim().isEmpty || _region.text.trim().isEmpty) {
      _showMessage('Complete all credential fields.', isError: true);
      return;
    }
    setState(() => _submitting = true);
    try {
      await widget.api.post('doctor-verifications', token: widget.token, body: {
        'specialty': _specialty.text.trim(),
        'license_number': _license.text.trim(),
        'issuing_region': _region.text.trim(),
      });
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
      await widget.api.patch('connections/requests/$requestId', token: widget.token, body: {'decision': decision});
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

  void _showMessage(String message, {bool isError = false}) {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      content: Text(message),
      backgroundColor: isError ? Theme.of(context).colorScheme.error : null,
    ));
  }

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 3,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('MEDCONNECT X'),
          actions: [
            IconButton(tooltip: 'Refresh', onPressed: _loading ? null : _load, icon: const Icon(Icons.refresh)),
            IconButton(tooltip: 'Sign out', onPressed: widget.onSignOut, icon: const Icon(Icons.logout)),
          ],
          bottom: const TabBar(tabs: [Tab(text: 'Verification'), Tab(text: 'Requests'), Tab(text: 'Connected')]),
        ),
        body: Column(
          children: [
            if (_error != null) _ErrorBanner(message: _error!, onRetry: _load),
            Expanded(
              child: _loading && _verification == null
                  ? const Center(child: CircularProgressIndicator())
                  : TabBarView(children: [
                      _buildVerification(),
                      _buildRequests(),
                      _buildConnections(),
                    ]),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildVerification() {
    final status = _verification?['status'] as String?;
    if (status == 'approved') {
      return ListView(padding: const EdgeInsets.all(18), children: [
        _StatusCard(icon: Icons.verified, title: 'Your doctor account is verified', subtitle: 'Patients can now find you and request a care connection.'),
        const SizedBox(height: 14),
        Card(child: ListTile(title: Text(_verification?['specialty'] as String? ?? ''), subtitle: const Text('Approved specialty'), leading: const Icon(Icons.medical_services_outlined))),
      ]);
    }
    if (status == 'pending') {
      return ListView(padding: const EdgeInsets.all(18), children: [
        _StatusCard(icon: Icons.hourglass_top, title: 'Verification is pending', subtitle: 'An administrator will review your credentials before you can receive connection requests.'),
        const SizedBox(height: 14),
        Card(child: Column(children: [
          ListTile(title: Text(_verification?['specialty'] as String? ?? ''), subtitle: const Text('Specialty')),
          ListTile(title: Text(_verification?['license_number'] as String? ?? ''), subtitle: const Text('License number')),
          ListTile(title: Text(_verification?['issuing_region'] as String? ?? ''), subtitle: const Text('Issuing region')),
        ])),
      ]);
    }
    return ListView(padding: const EdgeInsets.all(18), children: [
      Text(status == 'rejected' ? 'Update your credentials' : 'Verify your doctor account', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
      const SizedBox(height: 6),
      const Text('Submit your license details for an administrator to review.'),
      if (status == 'rejected' && (_verification?['reviewer_note'] as String?) != null) ...[
        const SizedBox(height: 12),
        _Notice(message: 'Review note: ${_verification!['reviewer_note']}'),
      ],
      const SizedBox(height: 18),
      TextField(controller: _specialty, textCapitalization: TextCapitalization.words, decoration: const InputDecoration(labelText: 'Medical specialty')),
      const SizedBox(height: 12),
      TextField(controller: _license, decoration: const InputDecoration(labelText: 'Professional license number')),
      const SizedBox(height: 12),
      TextField(controller: _region, textCapitalization: TextCapitalization.words, decoration: const InputDecoration(labelText: 'Issuing region or jurisdiction')),
      const SizedBox(height: 16),
      FilledButton.icon(onPressed: _submitting ? null : _submitVerification, icon: const Icon(Icons.send_outlined), label: Text(_submitting ? 'Submitting…' : 'Submit for review')),
      const SizedBox(height: 10),
      const Text('Your license details are visible only to you and authorized administrators.', style: TextStyle(color: Colors.blueGrey, fontSize: 12)),
    ]);
  }

  Widget _buildRequests() {
    if (_verification?['status'] != 'approved') {
      return const _EmptyCard(icon: Icons.lock_outline, title: 'Verification required', subtitle: 'Connection requests appear here after your credentials are approved.');
    }
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(padding: const EdgeInsets.all(16), children: [
        Text('Patient requests', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
        const SizedBox(height: 12),
        if (_requests.isEmpty) const _EmptyCard(icon: Icons.inbox_outlined, title: 'No pending requests', subtitle: 'New patient requests will appear here.')
        else ..._requests.map((request) => Card(
          margin: const EdgeInsets.only(bottom: 10),
          child: Padding(
            padding: const EdgeInsets.all(15),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [const CircleAvatar(child: Icon(Icons.person_outline)), const SizedBox(width: 12), Expanded(child: Text(request['patient_name'] as String, style: const TextStyle(fontWeight: FontWeight.w700))), Text(_dateLabel(request['requested_at']))]),
              const SizedBox(height: 14),
              Row(mainAxisAlignment: MainAxisAlignment.end, children: [
                TextButton(onPressed: _busyId == request['id'] ? null : () => _respond(request['id'] as String, 'rejected'), child: const Text('Reject')),
                const SizedBox(width: 8),
                FilledButton(onPressed: _busyId == request['id'] ? null : () => _respond(request['id'] as String, 'accepted'), child: Text(_busyId == request['id'] ? 'Saving…' : 'Accept')),
              ]),
            ]),
          ),
        )),
      ]),
    );
  }

  Widget _buildConnections() {
    if (_verification?['status'] != 'approved') {
      return const _EmptyCard(icon: Icons.lock_outline, title: 'Verification required', subtitle: 'Patient connections become available after approval.');
    }
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(padding: const EdgeInsets.all(16), children: [
        Text('Connected patients', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
        const SizedBox(height: 12),
        if (_connections.isEmpty) const _EmptyCard(icon: Icons.link_off, title: 'No active connections', subtitle: 'Patients who accept your connection will appear here.')
        else ..._connections.map((connection) => Card(
          margin: const EdgeInsets.only(bottom: 10),
          child: ListTile(
            leading: const CircleAvatar(child: Icon(Icons.person_outline)),
            title: Text(connection['patient_name'] as String),
            subtitle: Text('Connected ${_dateLabel(connection['responded_at'])}'),
            trailing: TextButton(onPressed: _busyId == connection['id'] ? null : () => _revoke(connection['id'] as String), child: Text(_busyId == connection['id'] ? 'Saving…' : 'Revoke')),
          ),
        )),
      ]),
    );
  }
}

class _StatusChip extends StatelessWidget {
  const _StatusChip({required this.status});
  final String status;

  @override
  Widget build(BuildContext context) {
    final color = switch (status) {
      'accepted' => const Color(0xff247453),
      'rejected' => const Color(0xffa13c38),
      'revoked' => Colors.blueGrey,
      _ => const Color(0xff956517),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(color: color.withOpacity(.1), borderRadius: BorderRadius.circular(20)),
      child: Text(status, style: TextStyle(color: color, fontSize: 12, fontWeight: FontWeight.w700)),
    );
  }
}

class _EmptyCard extends StatelessWidget {
  const _EmptyCard({required this.icon, required this.title, required this.subtitle});
  final IconData icon;
  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) => Card(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(children: [
            Icon(icon, size: 34, color: Theme.of(context).colorScheme.primary),
            const SizedBox(height: 10),
            Text(title, style: const TextStyle(fontWeight: FontWeight.w700)),
            const SizedBox(height: 5),
            Text(subtitle, textAlign: TextAlign.center, style: TextStyle(color: Colors.blueGrey.shade600)),
          ]),
        ),
      );
}

class _StatusCard extends StatelessWidget {
  const _StatusCard({required this.icon, required this.title, required this.subtitle});
  final IconData icon;
  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) => Card(
        color: const Color(0xffe9f6f3),
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Icon(icon, color: Theme.of(context).colorScheme.primary),
            const SizedBox(width: 13),
            Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [Text(title, style: const TextStyle(fontWeight: FontWeight.w800)), const SizedBox(height: 5), Text(subtitle)])),
          ]),
        ),
      );
}

class _ErrorBanner extends StatelessWidget {
  const _ErrorBanner({required this.message, required this.onRetry});
  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) => MaterialBanner(
        content: Text(message),
        leading: const Icon(Icons.error_outline),
        actions: [TextButton(onPressed: onRetry, child: const Text('Retry'))],
      );
}

class _Notice extends StatelessWidget {
  const _Notice({required this.message});
  final String message;

  @override
  Widget build(BuildContext context) => Container(
        width: double.infinity,
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(color: const Color(0xfffff4dd), borderRadius: BorderRadius.circular(10)),
        child: Text(message),
      );
}

bool _requestCanBeRevoked(String status) => status == 'pending' || status == 'accepted';

String _dateLabel(dynamic value) {
  if (value is! String) return 'recently';
  final date = DateTime.tryParse(value)?.toLocal();
  if (date == null) return 'recently';
  return '${date.day}/${date.month}/${date.year}';
}

String _firstCharacter(String value) => value.isEmpty ? 'D' : String.fromCharCode(value.runes.first).toUpperCase();
