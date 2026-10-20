part of '../../main.dart';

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
  final _bio = TextEditingController();
  Map<String, dynamic>? _verification;
  Map<String, dynamic>? _profile;
  bool _bioPublic = false;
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
    _bio.dispose();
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
      Map<String, dynamic>? profile;
      try {
        final result = await widget.api.get('profile', token: widget.token);
        profile = Map<String, dynamic>.from(result as Map);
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
        _profile = profile;
        _bioPublic = profile?['bio_public'] as bool? ?? false;
        _requests = requests;
        _connections = connections;
        _appointments = appointments;
      });
      if (verification != null && _specialty.text.isEmpty) {
        _specialty.text = verification['specialty'] as String? ?? '';
        _license.text = verification['license_number'] as String? ?? '';
        _region.text = verification['issuing_region'] as String? ?? '';
      }
      if (profile != null && _bio.text.isEmpty) {
        _bio.text = profile['bio'] as String? ?? '';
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

  Future<void> _saveProfessionalProfile() async {
    setState(() => _submitting = true);
    try {
      await widget.api.post(
        'profile',
        token: widget.token,
        body: {
          'display_name': widget.user['full_name'],
          'specialty': _verification?['specialty'],
          'bio': _bio.text.trim().isEmpty ? null : _bio.text.trim(),
          'bio_public': _bioPublic,
          'phone_number': _profile?['phone_number'],
        },
      );
      if (mounted) _showMessage('Professional profile saved.');
      await _load();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _submitting = false);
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
          const SizedBox(height: 18),
          const _SectionHeading(
            title: 'Public professional profile',
            subtitle: 'Patients can see this bio in verified doctor discovery.',
          ),
          const SizedBox(height: 10),
          TextField(
            controller: _bio,
            minLines: 3,
            maxLines: 5,
            maxLength: 1000,
            decoration: const InputDecoration(
              labelText: 'Professional bio',
              hintText: 'Describe your experience and care approach.',
              alignLabelWithHint: true,
            ),
          ),
          CheckboxListTile(
            contentPadding: EdgeInsets.zero,
            value: _bioPublic,
            onChanged: (value) => setState(() => _bioPublic = value ?? false),
            title: const Text('Show this bio in doctor discovery'),
            subtitle: const Text(
              'Only turn this on if you want patients to see it.',
            ),
            controlAffinity: ListTileControlAffinity.leading,
          ),
          const SizedBox(height: 8),
          FilledButton.icon(
            onPressed: _submitting ? null : _saveProfessionalProfile,
            icon: const Icon(Icons.save_outlined),
            label: const Text('Save profile'),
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
