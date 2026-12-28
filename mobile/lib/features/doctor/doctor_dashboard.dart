import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import '../../models/care_models.dart';
import '../../repositories/care_repository.dart';
import '../../screens/video_call_screen.dart';
import '../../services/medconnect_api.dart';
import '../../theme/medconnect_design_system.dart';
import '../../widgets/glass_components.dart';
import '../../widgets/medication_safety_modal.dart';
import '../../widgets/shared_widgets.dart';
import '../chat/chat_screen.dart';
import '../appointments/reschedule_time_picker.dart';
import '../appointments/upcoming_appointment_banner.dart';
import 'availability_screen.dart';
import '../prescriptions/doctor_prescriptions_screen.dart';
import '../records/doctor_records_screen.dart';
import '../privacy/privacy_request_screen.dart';
import '../settings/preferences_screen.dart';
import 'clinical_copilot_modal.dart';
import '../patient/medical_timeline_modal.dart';
import 'xray_screening_screen.dart';
import 'ct_screening_screen.dart';
import 'radiology_review_section.dart';

class DoctorDashboard extends StatefulWidget {
  const DoctorDashboard({
    required this.api,
    required this.token,
    required this.user,
    this.initialTab = 0,
    required this.onSignOut,
    required this.onPreferencesChanged,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final Map<String, dynamic> user;
  final int initialTab;
  final VoidCallback onSignOut;
  final ValueChanged<Map<String, dynamic>> onPreferencesChanged;

  @override
  State<DoctorDashboard> createState() => _DoctorDashboardState();
}

class _DoctorDashboardState extends State<DoctorDashboard> {
  static const _xrayApiBaseUrl = String.fromEnvironment('XRAY_API_BASE_URL');
  static const _ctApiBaseUrl = String.fromEnvironment('CT_API_BASE_URL');
  late final MedConnectApi _xrayApi = _xrayApiBaseUrl.isNotEmpty
      ? MedConnectApi(baseUrl: _xrayApiBaseUrl)
      : widget.api;
  late final MedConnectApi _ctApi = _ctApiBaseUrl.isNotEmpty
      ? MedConnectApi(baseUrl: _ctApiBaseUrl)
      : _xrayApi;

  final _specialty = TextEditingController();
  final _license = TextEditingController();
  final _region = TextEditingController();
  final _bio = TextEditingController();
  List<int>? _verificationDocumentBytes;
  String? _verificationDocumentName;
  String? _verificationDocumentContentType;
  Map<String, dynamic>? _verification;
  Map<String, dynamic>? _profile;
  bool _bioPublic = false;
  List<Map<String, dynamic>> _requests = [];
  bool _hasMoreRequests = false;
  bool _loadingMoreRequests = false;
  List<Map<String, dynamic>> _connections = [];
  bool _hasMoreConnections = false;
  bool _loadingMoreConnections = false;
  List<Map<String, dynamic>> _appointments = [];
  String _priorityFilter = 'all';
  bool _showCancelledAppointments = false;
  bool _hasMoreAppointments = false;
  bool _loadingMoreAppointments = false;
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
    _verificationDocumentBytes = null;
    super.dispose();
  }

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
        final careRepository = CareRepository(widget.api, widget.token);
        final results = await Future.wait<Object>([
          careRepository.listIncomingRequests(limit: 50),
          careRepository.listConnections(limit: 50),
          careRepository.listAppointments(limit: 50),
        ]);
        requests = (results[0] as List<CareConnection>)
            .map((connection) => connection.toJson())
            .toList();
        _hasMoreRequests = requests.length == 50;
        connections = (results[1] as List<CareConnection>)
            .map((connection) => connection.toJson())
            .toList();
        _hasMoreConnections = connections.length == 50;
        appointments = (results[2] as List<AppointmentSummary>)
            .map((appointment) => appointment.toJson())
            .toList();
        _hasMoreAppointments = appointments.length == 50;
      }
      if (!mounted) return;
      setState(() {
        _verification = verification;
        _profile = profile;
        _bioPublic = profile?['bio_public'] as bool? ?? false;
        _requests = requests;
        _hasMoreRequests = requests.length == 50;
        _connections = connections;
        _hasMoreConnections = connections.length == 50;
        _appointments = appointments;
        _hasMoreAppointments = appointments.length == 50;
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
    if (_verificationDocumentBytes == null) {
      final selected = await _pickVerificationDocument();
      if (!selected) return;
    }
    final documentBytes = _verificationDocumentBytes;
    final documentName = _verificationDocumentName;
    final documentType = _verificationDocumentContentType;
    if (documentBytes == null || documentName == null || documentType == null) {
      _showMessage('Choose a license document before submitting.', isError: true);
      return;
    }
    setState(() => _submitting = true);
    try {
      await widget.api.postMultipart(
        path: 'doctor-verifications/with-document',
        token: widget.token,
        bytes: documentBytes,
        filename: documentName,
        contentType: documentType,
        fields: {
          'specialty': _specialty.text.trim(),
          'license_number': _license.text.trim(),
          'issuing_region': _region.text.trim(),
        },
      );
      if (mounted) {
        setState(() {
          _verificationDocumentBytes = null;
          _verificationDocumentName = null;
          _verificationDocumentContentType = null;
        });
        _showMessage('Credentials and license document submitted for review.');
      }
      await _load();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  Future<bool> _pickVerificationDocument() async {
    final result = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: const ['pdf', 'jpg', 'jpeg', 'png'],
      withData: true,
    );
    if (result == null || result.files.isEmpty) return false;
    final file = result.files.first;
    if (file.size > 20 * 1024 * 1024) {
      _showMessage('Choose a PDF, JPG, or PNG smaller than 20 MB.', isError: true);
      return false;
    }
    final bytes = file.bytes;
    if (bytes == null || bytes.isEmpty) {
      _showMessage('This file could not be read. Please choose it again.', isError: true);
      return false;
    }
    final extension = (file.extension ?? '').toLowerCase();
    final contentType = switch (extension) {
      'pdf' => 'application/pdf',
      'jpg' || 'jpeg' => 'image/jpeg',
      'png' => 'image/png',
      _ => null,
    };
    if (contentType == null) {
      _showMessage('Choose a PDF, JPG, or PNG document.', isError: true);
      return false;
    }
    if (!mounted) return false;
    setState(() {
      _verificationDocumentBytes = bytes;
      _verificationDocumentName = file.name;
      _verificationDocumentContentType = contentType;
    });
    return true;
  }

  Future<void> _attachPendingVerificationDocument() async {
    final selected = await _pickVerificationDocument();
    if (!selected || !mounted) return;
    final bytes = _verificationDocumentBytes;
    final name = _verificationDocumentName;
    final contentType = _verificationDocumentContentType;
    if (bytes == null || name == null || contentType == null) return;
    setState(() => _submitting = true);
    try {
      await widget.api.postMultipart(
        path: 'doctor-verifications/me/document',
        token: widget.token,
        bytes: bytes,
        filename: name,
        contentType: contentType,
      );
      if (mounted) {
        setState(() {
          _verificationDocumentBytes = null;
          _verificationDocumentName = null;
          _verificationDocumentContentType = null;
        });
        _showMessage('License document uploaded for review.');
      }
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

  Future<void> _loadMoreRequests() async {
    if (_loadingMoreRequests || !_hasMoreRequests || _requests.isEmpty) return;
    final last = _requests.last;
    setState(() => _loadingMoreRequests = true);
    try {
      final page = await CareRepository(widget.api, widget.token)
          .listIncomingRequests(
            limit: 50,
            afterRequestedAt: last['requested_at'] as String,
            afterConnectionId: last['id'] as String,
          );
      if (!mounted) return;
      final records = page.map((connection) => connection.toJson()).toList();
      setState(() {
        _requests = [..._requests, ...records];
        _hasMoreRequests = records.length == 50;
      });
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _loadingMoreRequests = false);
    }
  }

  Future<void> _loadMoreConnections() async {
    if (_loadingMoreConnections ||
        !_hasMoreConnections ||
        _connections.isEmpty) {
      return;
    }
    final last = _connections.last;
    setState(() => _loadingMoreConnections = true);
    try {
      final page = await CareRepository(widget.api, widget.token)
          .listConnections(
            limit: 50,
            beforeRequestedAt: last['requested_at'] as String,
            beforeConnectionId: last['id'] as String,
          );
      if (!mounted) return;
      final records = page.map((connection) => connection.toJson()).toList();
      setState(() {
        _connections = [..._connections, ...records];
        _hasMoreConnections = records.length == 50;
      });
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _loadingMoreConnections = false);
    }
  }

  Future<void> _loadMoreAppointments() async {
    if (_loadingMoreAppointments ||
        !_hasMoreAppointments ||
        _appointments.isEmpty) {
      return;
    }
    final last = _appointments.last;
    setState(() => _loadingMoreAppointments = true);
    try {
      final page = await CareRepository(widget.api, widget.token)
          .listAppointments(
            limit: 50,
            afterStartsAt: last['starts_at'] as String,
            afterCreatedAt: last['created_at'] as String,
            afterAppointmentId: last['id'] as String,
          );
      if (!mounted) return;
      final records = page.map((appointment) => appointment.toJson()).toList();
      setState(() {
        _appointments = [..._appointments, ...records];
        _hasMoreAppointments = records.length == 50;
      });
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _loadingMoreAppointments = false);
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

  Future<void> _rescheduleAppointment(Map<String, dynamic> appointment) async {
    final current = DateTime.parse(appointment['starts_at'] as String)
        .toLocal();
    final end = DateTime.parse(appointment['ends_at'] as String).toLocal();
    final slot = await chooseRescheduleTime(
      context,
      current,
      end.difference(current),
    );
    if (slot == null) return;
    try {
      await widget.api.post(
        'appointments/${appointment['id']}/reschedule',
        token: widget.token,
        body: {
          'starts_at': slot.start.toUtc().toIso8601String(),
          'ends_at': slot.end.toUtc().toIso8601String(),
        },
      );
      _showMessage('Reschedule request sent.');
      await _load();
    } on ApiException catch (error) {
      _showMessage(error.message, isError: true);
    }
  }

  Future<void> _answerReschedule(String id, String decision) async {
    try {
      await widget.api.patch(
        'appointments/$id/reschedule',
        token: widget.token,
        body: {'decision': decision},
      );
      _showMessage(
        decision == 'accepted'
            ? 'New appointment time confirmed.'
            : 'Reschedule request declined.',
      );
      await _load();
    } on ApiException catch (error) {
      _showMessage(error.message, isError: true);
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
          userId: widget.user['id'] as String? ?? '',
          userName: widget.user['full_name'] as String? ?? 'Doctor',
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
      length: 8,
      initialIndex: widget.initialTab,
      child: Scaffold(
        appBar: DashboardAppBar(
          user: {
            ...widget.user,
            if (_profile?['photo_url'] != null) 'photo_url': _profile!['photo_url'],
          },
          onRefresh: _loading ? null : _load,
          onSignOut: widget.onSignOut,
          onSettings: () async {
            final updated = await Navigator.of(context)
                .push<Map<String, dynamic>>(
                  MaterialPageRoute(
                    builder: (_) =>
                        PreferencesScreen(api: widget.api, token: widget.token),
                  ),
                );
            if (updated != null) {
              widget.onPreferencesChanged(updated);
              _load();
            }
          },
        ),
        bottomNavigationBar: const DashboardTabs(
          tabs: [
            Tab(icon: Icon(Icons.verified_user_outlined), text: 'Verify'),
            Tab(icon: Icon(Icons.inbox_outlined), text: 'Requests'),
            Tab(icon: Icon(Icons.people_outline), text: 'Connected'),
            Tab(icon: Icon(Icons.calendar_month_outlined), text: 'Visits'),
            Tab(icon: Icon(Icons.privacy_tip_outlined), text: 'Privacy'),
            Tab(icon: Icon(Icons.monitor_heart_outlined), text: 'X-ray'),
            Tab(icon: Icon(Icons.medical_services_outlined), text: 'CT'),
            Tab(icon: Icon(Icons.biotech_outlined), text: 'Radiology'),
          ],
        ),
        body: Column(
          children: [
            if (_error != null) ErrorBanner(message: _error!, onRetry: _load),
            Expanded(
              child: _loading && _verification == null
                  ? const LoadingState(message: 'Loading your practice')
                  : TabBarView(
                      children: [
                        _buildVerification(),
                        _buildRequests(),
                        _buildConnections(),
                        _buildAppointments(),
                        PrivacyRequestScreen(
                          api: widget.api,
                          token: widget.token,
                        ),
                        XrayScreeningScreen(
                          api: _xrayApi,
                          token: widget.token,
                          connections: _connections,
                          isRadiologist:
                              _verification?['status'] == 'approved' &&
                              ((_verification?['specialty'] as String?)
                                      ?.toLowerCase()
                                      .contains('radiolog') ??
                                  false),
                        ),
                        CtScreeningScreen(
                          api: _ctApi,
                          token: widget.token,
                          connections: _connections,
                          isRadiologist:
                              _verification?['status'] == 'approved' &&
                              ((_verification?['specialty'] as String?)
                                      ?.toLowerCase()
                                      .contains('radiolog') ??
                                  false),
                        ),
                        RadiologyReviewSection(
                          api: widget.api,
                          token: widget.token,
                        ),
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
          const SectionHeading(
            title: 'Your credentials',
            subtitle: 'Your professional status at a glance',
          ),
          const SizedBox(height: 16),
          StatusCard(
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
          const SectionHeading(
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
          const SizedBox(height: 10),
          OutlinedButton.icon(
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute<void>(
                builder: (_) => DoctorAvailabilityScreen(
                  api: widget.api,
                  token: widget.token,
                ),
              ),
            ),
            icon: const Icon(Icons.schedule_outlined),
            label: const Text('Manage appointment availability'),
          ),
        ],
      );
    }
    if (status == 'pending') {
      return ListView(
        padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
        children: [
          const SectionHeading(
            title: 'Verification status',
            subtitle: 'We’ll update you after your details are reviewed',
          ),
          const SizedBox(height: 16),
          StatusCard(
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
                ListTile(
                  leading: Icon(
                    _verification?['has_verification_document'] == true
                        ? Icons.verified_outlined
                        : Icons.upload_file_outlined,
                  ),
                  title: Text(
                    _verification?['has_verification_document'] == true
                        ? 'License document received'
                        : 'License document required',
                  ),
                  subtitle: Text(
                    _verification?['has_verification_document'] == true
                        ? 'Your proof is stored privately for administrator review.'
                        : 'Upload a PDF, JPG, or PNG so an administrator can review your license.',
                  ),
                ),
              ],
            ),
          ),
          if (_verification?['has_verification_document'] != true) ...[
            const SizedBox(height: 12),
            OutlinedButton.icon(
              onPressed: _submitting ? null : _attachPendingVerificationDocument,
              icon: const Icon(Icons.upload_file_outlined),
              label: Text(_submitting ? 'Uploading…' : 'Upload license document'),
            ),
          ],
        ],
      );
    }
    return ListView(
      padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
      children: [
        SectionHeading(
          title: status == 'rejected'
              ? 'Update your credentials'
              : 'Verify your account',
          subtitle: 'Submit your professional details for review.',
        ),
        if (status == 'rejected' &&
            (_verification?['reviewer_note'] as String?) != null) ...[
          const SizedBox(height: 12),
          Notice(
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
        const SizedBox(height: 14),
        OutlinedButton.icon(
          onPressed: _submitting ? null : _pickVerificationDocument,
          icon: const Icon(Icons.upload_file_outlined),
          label: Text(
            _verificationDocumentName == null
                ? 'Choose license verification document'
                : 'Change document: $_verificationDocumentName',
          ),
        ),
        const SizedBox(height: 6),
        Text(
          'Required for review. PDF, JPG, or PNG; maximum 20 MB. Visible only to you and authorized administrators.',
          style: TextStyle(
            color: Theme.of(context).colorScheme.onSurfaceVariant,
            fontSize: 12,
            height: 1.4,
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
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(
              Icons.lock_outline,
              size: 16,
              color: Theme.of(context).colorScheme.onSurfaceVariant,
            ),
            SizedBox(width: 7),
            Expanded(
              child: Text(
                'Your license details and proof are visible only to you and authorized administrators.',
                style: TextStyle(
                  color: Theme.of(context).colorScheme.onSurfaceVariant,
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

  Map<String, dynamic>? get _nextConfirmedAppointment {
    final upcoming =
        _appointments
            .where(
              (item) =>
                  item['status'] == 'confirmed' &&
                  DateTime.tryParse(item['starts_at'] as String)
                          ?.isAfter(DateTime.now()) ==
                      true,
            )
            .toList()
          ..sort(
            (a, b) =>
                DateTime.parse(a['starts_at'] as String)
                    .compareTo(DateTime.parse(b['starts_at'] as String)),
          );
    return upcoming.isEmpty ? null : upcoming.first;
  }

  Widget _buildRequests() {
    if (_verification?['status'] != 'approved') {
      return const Padding(
        padding: EdgeInsets.all(18),
        child: EmptyCard(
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
          const SectionHeading(
            title: 'Patient requests',
            subtitle: 'Review requests to connect with your practice',
          ),
          const SizedBox(height: 16),
          if (_requests.isEmpty)
            const EmptyCard(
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
                          Text(formatDateLabel(request['requested_at'])),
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
                            child: ButtonLabel(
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
          if (_hasMoreRequests)
            _loadOlderButton(_loadingMoreRequests, _loadMoreRequests),
        ],
      ),
    );
  }

  Widget _buildConnections() {
    if (_verification?['status'] != 'approved') {
      return const Padding(
        padding: EdgeInsets.all(18),
        child: EmptyCard(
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
          const SectionHeading(
            title: 'Connected patients',
            subtitle: 'Patients currently connected to your care',
          ),
          const SizedBox(height: 16),
          if (_connections.isEmpty)
            const EmptyCard(
              icon: Icons.link_off,
              title: 'No active connections',
              subtitle: 'Patients who accept your connection will appear here.',
            )
          else
            ..._connections.map(
              (connection) => Card(
                margin: const EdgeInsets.only(bottom: 12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 14, 12, 12),
                      child: Row(
                        children: [
                          CircleAvatar(
                            backgroundColor:
                                Theme.of(context).colorScheme.primaryContainer,
                            foregroundColor:
                                Theme.of(context).colorScheme.primary,
                            child: Text(
                              (connection['patient_name'] as String? ?? 'P')
                                      .trim()
                                      .isNotEmpty
                                  ? (connection['patient_name'] as String)
                                      .trim()[0]
                                      .toUpperCase()
                                  : 'P',
                              style: const TextStyle(
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  connection['patient_name'] as String? ??
                                      'Patient',
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: const TextStyle(
                                    fontWeight: FontWeight.bold,
                                    fontSize: 16,
                                  ),
                                ),
                                const SizedBox(height: 2),
                                Text(
                                  'Connected ${formatDateLabel(connection['responded_at'])}',
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: Theme.of(context).textTheme.bodySmall,
                                ),
                              ],
                            ),
                          ),
                          TextButton(
                            style: TextButton.styleFrom(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 10,
                                vertical: 6,
                              ),
                              minimumSize: Size.zero,
                              tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                            ),
                            onPressed: _busyId == connection['id']
                                ? null
                                : () => _revoke(connection['id'] as String),
                            child: Text(
                              _busyId == connection['id']
                                  ? 'Saving…'
                                  : 'Revoke',
                              style: TextStyle(
                                color: Theme.of(context).colorScheme.error,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const Divider(height: 1),
                    Padding(
                      padding: const EdgeInsets.all(12),
                      child: Wrap(
                        spacing: 8,
                        runSpacing: 8,
                        children: [
                          FilledButton.tonalIcon(
                            style: FilledButton.styleFrom(
                              visualDensity: VisualDensity.compact,
                              padding: const EdgeInsets.symmetric(
                                horizontal: 12,
                                vertical: 8,
                              ),
                            ),
                            onPressed: () => _openChat(connection),
                            icon: const Icon(
                              Icons.chat_bubble_outline_rounded,
                              size: 16,
                            ),
                            label: const Text('Chat'),
                          ),
                          FilledButton.tonalIcon(
                            style: FilledButton.styleFrom(
                              visualDensity: VisualDensity.compact,
                              padding: const EdgeInsets.symmetric(
                                horizontal: 12,
                                vertical: 8,
                              ),
                            ),
                            onPressed: () => _openPatientRecords(connection),
                            icon: const Icon(
                              Icons.folder_open_outlined,
                              size: 16,
                            ),
                            label: const Text('Records'),
                          ),
                          FilledButton.tonalIcon(
                            style: FilledButton.styleFrom(
                              visualDensity: VisualDensity.compact,
                              padding: const EdgeInsets.symmetric(
                                horizontal: 12,
                                vertical: 8,
                              ),
                            ),
                            onPressed: () => showDialog(
                              context: context,
                              builder: (_) => ClinicalCopilotModal(
                                api: widget.api,
                                token: widget.token,
                                patientId: connection['patient_id'] as String,
                                patientName: connection['patient_name'] as String,
                                connectionId: connection['id'] as String,
                              ),
                            ),
                            icon: const Icon(
                              Icons.auto_awesome,
                              size: 16,
                              color: MedConnectTokens.brand,
                            ),
                            label: const Text('AI Copilot'),
                          ),
                          FilledButton.tonalIcon(
                            style: FilledButton.styleFrom(
                              visualDensity: VisualDensity.compact,
                              padding: const EdgeInsets.symmetric(
                                horizontal: 12,
                                vertical: 8,
                              ),
                            ),
                            onPressed: () => showDialog(
                              context: context,
                              builder: (_) => MedicalTimelineModal(
                                api: widget.api,
                                token: widget.token,
                                patientId: connection['patient_id'] as String,
                              ),
                            ),
                            icon: const Icon(
                              Icons.timeline,
                              size: 16,
                              color: MedConnectTokens.brand,
                            ),
                            label: const Text('Timeline'),
                          ),
                          OutlinedButton.icon(
                            style: OutlinedButton.styleFrom(
                              visualDensity: VisualDensity.compact,
                              padding: const EdgeInsets.symmetric(
                                horizontal: 12,
                                vertical: 8,
                              ),
                            ),
                            onPressed: () => _openPrescriptions(connection),
                            icon: const Icon(
                              Icons.medication_outlined,
                              size: 16,
                            ),
                            label: const Text('Prescriptions'),
                          ),
                          OutlinedButton.icon(
                            style: OutlinedButton.styleFrom(
                              visualDensity: VisualDensity.compact,
                              padding: const EdgeInsets.symmetric(
                                horizontal: 12,
                                vertical: 8,
                              ),
                            ),
                            onPressed: () => showDialog(
                              context: context,
                              builder: (_) => MedicationSafetyModal(
                                api: widget.api,
                                token: widget.token,
                              ),
                            ),
                            icon: const Icon(
                              Icons.medication_liquid_outlined,
                              size: 16,
                            ),
                            label: const Text('Safety Check'),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),
          if (_hasMoreConnections)
            _loadOlderButton(_loadingMoreConnections, _loadMoreConnections),
        ],
      ),
    );
  }

  Widget _buildAppointments() {
    if (_verification?['status'] != 'approved') {
      return const Padding(
        padding: EdgeInsets.all(18),
        child: EmptyCard(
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
          const SectionHeading(
            title: 'Appointments',
            subtitle: 'Review patient requests and manage scheduled visits',
          ),
          const SizedBox(height: 16),
          if (_nextConfirmedAppointment != null)
            UpcomingAppointmentBanner(
              appointment: _nextConfirmedAppointment!,
              isDoctor: true,
              onJoinVideoCall: () => _joinVideoCall(_nextConfirmedAppointment!),
              onReschedule: () =>
                  _rescheduleAppointment(_nextConfirmedAppointment!),
            ),
          if (_appointments.isEmpty)
            const EmptyCard(
              icon: Icons.calendar_month_outlined,
              title: 'No appointments yet',
              subtitle: 'Patient appointment requests will appear here.',
            )
          else ...[
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Text(
                'Sorted by patient condition priority (active visits first)',
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ),
            SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.only(bottom: 10),
              child: Row(
                children: [
                  for (final option in const [
                    ('all', 'All'),
                    ('urgent', 'Urgent'),
                    ('high', 'High'),
                    ('normal', 'Normal'),
                  ])
                    Padding(
                      padding: const EdgeInsets.only(right: 8),
                      child: ChoiceChip(
                        label: Text(option.$2),
                        selected: _priorityFilter == option.$1,
                        onSelected: (_) =>
                            setState(() => _priorityFilter = option.$1),
                      ),
                    ),
                  if (_appointments.any(
                    (item) =>
                        item['status'] == 'cancelled' ||
                        item['status'] == 'declined',
                  ))
                    FilterChip(
                      label: Text(
                        _showCancelledAppointments
                            ? 'Hide cancelled'
                            : 'Show cancelled',
                      ),
                      selected: _showCancelledAppointments,
                      onSelected: (value) =>
                          setState(() => _showCancelledAppointments = value),
                    ),
                ],
              ),
            ),
            ..._appointments
                .where(
                  (item) =>
                      item['id'] != _nextConfirmedAppointment?['id'] &&
                      (_showCancelledAppointments ||
                          (item['status'] != 'cancelled' &&
                              item['status'] != 'declined')) &&
                      (_priorityFilter == 'all' ||
                          ((item['priority_level'] as String?) ?? 'normal') ==
                              _priorityFilter),
                )
                .toList()
                .asMap()
                .entries
                .map((entry) {
              final appointment = entry.value;
              final priorityLevel =
                  (appointment['priority_level'] as String?) ?? 'normal';
              final priorityScore =
                  (appointment['priority_score'] as num?)?.toInt() ?? 0;
              final priorityReason = appointment['priority_reason'] as String?;
              final priorityColor = priorityLevel == 'urgent'
                  ? Colors.red.shade400
                  : priorityLevel == 'high'
                      ? Colors.orange.shade400
                      : null;
              return EntranceAnimation(
                index: entry.key,
                child: Card(
                  margin: const EdgeInsets.only(bottom: 10),
                  clipBehavior: Clip.antiAlias,
                  child: Container(
                    decoration: priorityColor == null
                        ? null
                        : BoxDecoration(
                            border: Border(
                              left: BorderSide(color: priorityColor, width: 4),
                            ),
                          ),
                    child: Column(
                      children: [
                      ListTile(
                        title: Row(
                          children: [
                            Expanded(
                              child: Text(appointment['patient_name'] as String),
                            ),
                            if (priorityColor != null) ...[
                              const SizedBox(width: 6),
                              Container(
                                padding: const EdgeInsets.symmetric(
                                  horizontal: 8,
                                  vertical: 2,
                                ),
                                decoration: BoxDecoration(
                                  color: priorityColor.withValues(alpha: 0.16),
                                  borderRadius: BorderRadius.circular(12),
                                  border: Border.all(
                                    color: priorityColor.withValues(alpha: 0.6),
                                  ),
                                ),
                                child: Text(
                                  priorityLevel == 'urgent'
                                      ? 'Urgent · $priorityScore'
                                      : 'High · $priorityScore',
                                  style: TextStyle(
                                    fontSize: 11,
                                    fontWeight: FontWeight.w600,
                                    color: priorityColor,
                                  ),
                                ),
                              ),
                            ],
                          ],
                        ),
                        subtitle: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Text(
                              formatAppointmentTime(
                                appointment['starts_at'] as String,
                              ),
                            ),
                            if ((appointment['reason'] as String?)?.isNotEmpty ??
                                false)
                              Text(
                                'Reason: ${appointment['reason']}',
                                style: const TextStyle(fontSize: 12),
                              ),
                            if (priorityReason != null &&
                                priorityReason.isNotEmpty)
                              Text(
                                priorityReason,
                                style: TextStyle(
                                  fontSize: 12,
                                  color: priorityColor,
                                ),
                              ),
                          ],
                        ),
                        leading: const CircleAvatar(
                          child: Icon(Icons.person_outline),
                        ),
                        trailing: StatusChip(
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
                          child: Wrap(
                            alignment: WrapAlignment.end,
                            crossAxisAlignment: WrapCrossAlignment.center,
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
                                if (appointment['proposed_starts_at'] != null &&
                                    appointment['reschedule_requested_by_user_id'] !=
                                        widget.user['id']) ...[
                                  Text(
                                    'Proposed: ${formatAppointmentTime(appointment['proposed_starts_at'] as String)}',
                                  ),
                                  TextButton(
                                    onPressed: () => _answerReschedule(
                                      appointment['id'] as String,
                                      'declined',
                                    ),
                                    child: const Text('Decline change'),
                                  ),
                                  FilledButton(
                                    onPressed: () => _answerReschedule(
                                      appointment['id'] as String,
                                      'accepted',
                                    ),
                                    child: const Text('Accept change'),
                                  ),
                                ] else if (appointment['proposed_starts_at'] ==
                                    null)
                                  TextButton.icon(
                                    onPressed: () =>
                                        _rescheduleAppointment(appointment),
                                    icon: const Icon(
                                      Icons.edit_calendar_outlined,
                                    ),
                                    label: const Text('Request new time'),
                                  ),
                                if (appointment['proposed_starts_at'] != null &&
                                    appointment['reschedule_requested_by_user_id'] ==
                                        widget.user['id'])
                                  const Padding(
                                    padding: EdgeInsets.all(8),
                                    child: Text(
                                      'Waiting for the other participant to respond.',
                                    ),
                                  ),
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
              );
                }),
          ],
          if (_hasMoreAppointments)
            _loadOlderButton(_loadingMoreAppointments, _loadMoreAppointments),
        ],
      ),
    );
  }

  Widget _loadOlderButton(bool loading, VoidCallback onPressed) => Align(
    alignment: Alignment.center,
    child: TextButton.icon(
      onPressed: loading ? null : onPressed,
      icon: loading
          ? const SizedBox.square(
              dimension: 16,
              child: CircularProgressIndicator(strokeWidth: 2),
            )
          : const Icon(Icons.expand_more_rounded),
      label: Text(loading ? 'Loading…' : 'Load older'),
    ),
  );
}
