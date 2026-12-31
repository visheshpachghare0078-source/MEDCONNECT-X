import 'package:dio/dio.dart';
import 'package:flutter/material.dart';

import '../../models/care_models.dart';
import '../../repositories/care_repository.dart';
import '../../screens/video_call_screen.dart';
import '../../services/medconnect_api.dart';
import '../../widgets/profile_photo_avatar.dart';
import '../../theme/medconnect_design_system.dart';
import '../../widgets/glass_components.dart';
import '../../widgets/medical_record_card.dart';
import '../../widgets/medication_safety_modal.dart';
import '../../widgets/prescription_card.dart';
import '../../widgets/shared_widgets.dart';
import '../appointments/appointment_cancellation_modal.dart';
import '../appointments/doctor_slot_booking_modal.dart';
import '../appointments/upcoming_appointment_banner.dart';
import '../chat/chat_screen.dart';
import '../doctor/doctor_profile_modal.dart';
import '../doctor/xray_screening_screen.dart';
import '../doctor/ct_screening_screen.dart';
import '../appointments/reschedule_time_picker.dart';
import '../privacy/privacy_request_screen.dart';
import '../settings/preferences_screen.dart';
import 'care_navigator_screen.dart';
import 'lab_report_ocr_modal.dart';
import 'medical_timeline_modal.dart';
import 'request_category_modal.dart';
import 'smart_intake_modal.dart';
import 'vitals_tracker_card.dart';

class PatientDashboard extends StatefulWidget {
  const PatientDashboard({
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
  State<PatientDashboard> createState() => _PatientDashboardState();
}

class _PatientDashboardState extends State<PatientDashboard>
    with SingleTickerProviderStateMixin {
  static const _xrayApiBaseUrl = String.fromEnvironment('XRAY_API_BASE_URL');
  static const _ctApiBaseUrl = String.fromEnvironment('CT_API_BASE_URL');
  late final MedConnectApi _xrayApi = _xrayApiBaseUrl.isNotEmpty
      ? MedConnectApi(baseUrl: _xrayApiBaseUrl)
      : widget.api;
  late final MedConnectApi _ctApi = _ctApiBaseUrl.isNotEmpty
      ? MedConnectApi(baseUrl: _ctApiBaseUrl)
      : _xrayApi;

  final _search = TextEditingController();
  final _regionFilter = TextEditingController();
  late final TabController _tabController;
  CancelToken? _doctorSearchCancelToken;
  int _loadRevision = 0;
  List<Map<String, dynamic>> _doctors = [];
  bool _hasMoreDoctors = false;
  bool _loadingMoreDoctors = false;
  List<Map<String, dynamic>> _requests = [];
  List<Map<String, dynamic>> _coordinationRequests = [];
  bool _hasMoreRequests = false;
  bool _loadingMoreRequests = false;
  List<Map<String, dynamic>> _connections = [];
  bool _hasMoreConnections = false;
  bool _loadingMoreConnections = false;
  List<Map<String, dynamic>> _appointments = [];
  bool _showCancelledAppointments = false;
  bool _hasMoreAppointments = false;
  bool _loadingMoreAppointments = false;
  List<Map<String, dynamic>> _medicalRecords = [];
  bool _hasMoreMedicalRecords = false;
  bool _loadingMoreMedicalRecords = false;
  List<Map<String, dynamic>> _prescriptions = [];
  List<Map<String, dynamic>> _approvedSummaries = [];
  bool _hasMorePrescriptions = false;
  bool _loadingMorePrescriptions = false;
  bool _loading = true;
  String? _error;
  String? _busyId;
  String? _photoUrl;
  int? _availableWeekday;
  String? _availableAt;
  String _selectedSpecialty = 'All';

  static const List<String> _specialties = [
    'All',
    'Cardiology',
    'Dermatology',
    'Pediatrics',
    'Neurology',
    'General Medicine',
    'Orthopedics',
  ];

  List<Map<String, dynamic>> get _filteredDoctors {
    if (_selectedSpecialty == 'All') return _doctors;
    return _doctors.where((doctor) {
      final spec = (doctor['specialty'] as String? ?? '').toLowerCase();
      return spec.contains(_selectedSpecialty.toLowerCase());
    }).toList();
  }

  @override
  void initState() {
    super.initState();
    _tabController = TabController(
      length: 8,
      vsync: this,
      initialIndex: widget.initialTab,
    );
    _load();
  }

  @override
  void dispose() {
    _doctorSearchCancelToken?.cancel('Patient dashboard disposed.');
    _search.dispose();
    _regionFilter.dispose();
    _tabController.dispose();
    super.dispose();
  }

  List<Map<String, dynamic>> _asRecords(dynamic value) => (value as List)
      .map((item) => Map<String, dynamic>.from(item as Map))
      .toList();

  Future<void> _load() async {
    if (!mounted) return;
    final revision = ++_loadRevision;
    _doctorSearchCancelToken?.cancel('Superseded by a newer dashboard load.');
    final doctorSearchCancelToken = CancelToken();
    _doctorSearchCancelToken = doctorSearchCancelToken;
    _loadApprovedSummaries();
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final query = _search.text.trim();
      final careRepository = CareRepository(widget.api, widget.token);
      final doctorsFuture = careRepository.listDoctors(
        nameQuery: query,
        region: _regionFilter.text.trim(),
        availableWeekday: _availableWeekday,
        availableAt: _availableAt,
        limit: 25,
        cancelToken: doctorSearchCancelToken,
      );
      final results = await Future.wait([
        careRepository.listOutgoingRequests(limit: 50),
        careRepository.listConnections(limit: 50),
        careRepository.listAppointments(limit: 50),
        widget.api.get(
          'medical-records',
          token: widget.token,
          query: {'limit': 50},
        ),
        widget.api.get(
          'prescriptions',
          token: widget.token,
          query: {'limit': 50},
        ),
        widget.api.get(
          'profile',
          token: widget.token,
        ),
        widget.api.get(
          'coordination-requests',
          token: widget.token,
          query: {'limit': 100},
        ),
      ]);
      final doctors = await doctorsFuture;
      if (!mounted || revision != _loadRevision) return;
      setState(() {
        _doctors = doctors.map((doctor) => doctor.toJson()).toList();
        _hasMoreDoctors = _doctors.length == 25;
        _requests = (results[0] as List<CareConnection>)
            .map((connection) => connection.toJson())
            .toList();
        _hasMoreRequests = _requests.length == 50;
        _connections = (results[1] as List<CareConnection>)
            .map((connection) => connection.toJson())
            .toList();
        _hasMoreConnections = _connections.length == 50;
        _appointments = (results[2] as List<AppointmentSummary>)
            .map((appointment) => appointment.toJson())
            .toList();
        _hasMoreAppointments = _appointments.length == 50;
        _medicalRecords = _asRecords(results[3]);
        _hasMoreMedicalRecords = _medicalRecords.length == 50;
        _prescriptions = _asRecords(results[4]);
        _hasMorePrescriptions = _prescriptions.length == 50;
        if (results.length > 5 && results[5] is Map) {
          _photoUrl = (results[5] as Map)['photo_url'] as String?;
        }
        _coordinationRequests = _asRecords(results[6]);
      });
    } on ApiException catch (error) {
      if (mounted && revision == _loadRevision) {
        setState(() => _error = error.message);
      }
    } on DioException catch (error) {
      if (!CancelToken.isCancel(error) &&
          mounted &&
          revision == _loadRevision) {
        setState(() => _error = 'Unable to load your care dashboard.');
      }
    } catch (_) {
      if (mounted && revision == _loadRevision) {
        setState(() => _error = 'Unable to load your care dashboard.');
      }
    } finally {
      if (mounted && revision == _loadRevision) {
        setState(() => _loading = false);
      }
    }
  }

  Future<void> _loadApprovedSummaries() async {
    final patientId = widget.user['id']?.toString();
    if (patientId == null || patientId.isEmpty) return;
    try {
      final res = await widget.api.get(
        'patients/$patientId/clinical-summaries',
        token: widget.token,
      );
      if (!mounted || res is! List) return;
      setState(() {
        _approvedSummaries = res
            .whereType<Map>()
            .map((item) => Map<String, dynamic>.from(item))
            .where((item) => item['is_doctor_approved'] == true)
            .toList(growable: false);
      });
    } catch (_) {
      // Optional section; keep Records usable if backend route isn't deployed yet.
    }
  }

  Future<void> _loadMoreMedicalRecords() async {
    if (_loadingMoreMedicalRecords ||
        !_hasMoreMedicalRecords ||
        _medicalRecords.isEmpty) {
      return;
    }
    final oldest = _medicalRecords.last;
    setState(() => _loadingMoreMedicalRecords = true);
    try {
      final result = await widget.api.get(
        'medical-records',
        token: widget.token,
        query: {
          'limit': 50,
          'before_recorded_on': oldest['recorded_on'],
          'before_created_at': oldest['created_at'],
          'before_record_id': oldest['id'],
        },
      );
      if (!mounted) return;
      final page = _asRecords(result);
      setState(() {
        _medicalRecords = [..._medicalRecords, ...page];
        _hasMoreMedicalRecords = page.length == 50;
      });
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _loadingMoreMedicalRecords = false);
    }
  }

  Future<void> _loadMoreRequests() async {
    if (_loadingMoreRequests || !_hasMoreRequests || _requests.isEmpty) return;
    final oldest = _requests.last;
    setState(() => _loadingMoreRequests = true);
    try {
      final page = await CareRepository(widget.api, widget.token)
          .listOutgoingRequests(
            limit: 50,
            beforeRequestedAt: oldest['requested_at'] as String,
            beforeConnectionId: oldest['id'] as String,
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
    final oldest = _connections.last;
    setState(() => _loadingMoreConnections = true);
    try {
      final page = await CareRepository(widget.api, widget.token)
          .listConnections(
            limit: 50,
            beforeRequestedAt: oldest['requested_at'] as String,
            beforeConnectionId: oldest['id'] as String,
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

  Future<void> _loadMorePrescriptions() async {
    if (_loadingMorePrescriptions ||
        !_hasMorePrescriptions ||
        _prescriptions.isEmpty) {
      return;
    }
    final oldest = _prescriptions.last;
    setState(() => _loadingMorePrescriptions = true);
    try {
      final result = await widget.api.get(
        'prescriptions',
        token: widget.token,
        query: {
          'limit': 50,
          'before_created_at': oldest['created_at'],
          'before_prescription_id': oldest['id'],
        },
      );
      if (!mounted) return;
      final page = _asRecords(result);
      setState(() {
        _prescriptions = [..._prescriptions, ...page];
        _hasMorePrescriptions = page.length == 50;
      });
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _loadingMorePrescriptions = false);
    }
  }

  Future<void> _loadMoreDoctors() async {
    if (_loadingMoreDoctors || !_hasMoreDoctors) return;
    final revision = _loadRevision;
    final query = _search.text.trim();
    setState(() => _loadingMoreDoctors = true);
    try {
      final page = await CareRepository(widget.api, widget.token).listDoctors(
        nameQuery: query,
        region: _regionFilter.text.trim(),
        availableWeekday: _availableWeekday,
        availableAt: _availableAt,
        limit: 25,
        afterDoctorId: _doctors.last['doctor_id'] as String,
      );
      if (!mounted ||
          revision != _loadRevision ||
          query != _search.text.trim()) {
        return;
      }
      final records = page.map((doctor) => doctor.toJson()).toList();
      setState(() {
        _doctors = [..._doctors, ...records];
        _hasMoreDoctors = records.length == 25;
      });
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    } finally {
      if (mounted) setState(() => _loadingMoreDoctors = false);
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
    final connectionId = connection['id'] as String?;
    final doctorId = connection['doctor_id'] as String?;
    if (connectionId == null || doctorId == null) {
      _showMessage('Could not identify this doctor connection.', isError: true);
      return;
    }

    const durationMinutes = 60;
    final selectedSlot = await showDoctorSlotPicker(
      context: context,
      api: widget.api,
      token: widget.token,
      doctorId: doctorId,
      doctorName: (connection['doctor_name'] as String?) ?? 'Doctor',
      specialty: connection['specialty'] as String?,
      initialDate: DateTime.now(),
      durationMinutes: durationMinutes,
    );
    if (!mounted || selectedSlot == null) return;

    if (!selectedSlot.isAfter(DateTime.now())) {
      _showMessage('Choose a future appointment time.', isError: true);
      return;
    }

    final doctorName = (connection['doctor_name'] as String?) ?? 'Doctor';
    final isImmediate =
        selectedSlot.difference(DateTime.now()).inMinutes <= 15;
    final confirmedReason = await showDialog<String>(
      context: context,
      builder: (dialogContext) => _ConfirmAppointmentDialog(
        doctorName: doctorName,
        formattedTime: formatAppointmentTime(
          selectedSlot.toUtc().toIso8601String(),
        ),
        initialPriority: isImmediate ? 'urgent' : 'standard',
      ),
    );
    if (!mounted || confirmedReason == null) return;

    setState(() => _busyId = connectionId);
    try {
      await widget.api.post(
        'appointments',
        token: widget.token,
        body: {
          'connection_id': connectionId,
          'starts_at': selectedSlot.toUtc().toIso8601String(),
          'ends_at': selectedSlot
              .add(const Duration(minutes: durationMinutes))
              .toUtc()
              .toIso8601String(),
          if (confirmedReason.isNotEmpty) 'reason': confirmedReason,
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

  Future<void> _leaveAppointmentFeedback(String appointmentId) async {
    final payload = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (_) => _FeedbackDialog(appointmentId: appointmentId),
    );
    if (payload == null) return;
    try {
      await widget.api.post(
        'appointment-feedback',
        token: widget.token,
        body: payload,
      );
      if (mounted) _showMessage('Thank you for your feedback.');
      await _load();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message, isError: true);
    }
  }

  Future<void> _cancelAppointment(
    String appointmentId, [
    Map<String, dynamic>? appointment,
  ]) async {
    if (appointment != null) {
      final reason = await showAppointmentCancellationModal(
        context: context,
        doctorOrPatientName: (appointment['doctor_name'] as String?) ?? 'Doctor',
        appointmentTime: formatAppointmentTime(
          (appointment['starts_at'] as String?) ?? '',
        ),
      );
      if (reason == null || !mounted) return;
    }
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
    final duration = end.difference(current);
    final doctorId = appointment['doctor_id'] as String?;

    DateTimeRange? slot;
    if (doctorId != null && doctorId.isNotEmpty) {
      final durationMinutes = duration.inMinutes.clamp(15, 120);
      final pickedStart = await showDoctorSlotPicker(
        context: context,
        api: widget.api,
        token: widget.token,
        doctorId: doctorId,
        doctorName: (appointment['doctor_name'] as String?) ?? 'Doctor',
        specialty: appointment['specialty'] as String?,
        initialDate: current.isAfter(DateTime.now()) ? current : DateTime.now(),
        durationMinutes: durationMinutes,
      );
      if (pickedStart != null) {
        slot = DateTimeRange(
          start: pickedStart,
          end: pickedStart.add(Duration(minutes: durationMinutes)),
        );
      }
    } else {
      slot = await chooseRescheduleTime(context, current, duration);
    }
    if (!mounted || slot == null) return;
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
          peerName: appointment['doctor_name'] as String,
          userId: widget.user['id'] as String? ?? '',
          userName: widget.user['full_name'] as String? ?? 'Patient',
        ),
      ),
    );
  }

  Future<void> _addMedicalRecord() async {
    final record = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (_) => const _AddMedicalRecordDialog(),
    );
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

  String _coordinationCategoryLabel(String category) => switch (category) {
    'appointment_change' => 'Appointment help',
    'records_documents' => 'Records or document help',
    'account_connection' => 'Account or doctor-connection help',
    'prescription_records' => 'Existing prescription-record help',
    _ => 'Other support',
  };

  Future<void> _openRequestCategoryHelper() async {
    final destination = await showDialog<int>(
      context: context,
      builder: (_) => RequestCategoryModal(api: widget.api, token: widget.token),
    );
    if (destination != null && mounted) {
      await _load();
      if (mounted) _tabController.animateTo(destination);
    }
  }

  Future<void> _openCareNavigator() async {
    final destination = await Navigator.of(context).push<int>(
      MaterialPageRoute<int>(
        builder: (_) => CareNavigatorScreen(
          api: widget.api,
          token: widget.token,
          onOpenTab: (index) => Navigator.of(context).pop(index),
        ),
      ),
    );
    if (destination != null && mounted) _tabController.animateTo(destination);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
        appBar: DashboardAppBar(
          user: {
            ...widget.user,
            if (_photoUrl != null) 'photo_url': _photoUrl,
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
        bottomNavigationBar: DashboardTabs(
          controller: _tabController,
          tabs: [
            Tab(icon: Icon(Icons.search_rounded), text: 'Find care'),
            Tab(icon: Icon(Icons.outgoing_mail), text: 'Requests'),
            Tab(icon: Icon(Icons.link_rounded), text: 'Connected'),
            Tab(icon: Icon(Icons.calendar_month_outlined), text: 'Visits'),
            Tab(icon: Icon(Icons.folder_open_outlined), text: 'Records'),
            Tab(icon: Icon(Icons.monitor_heart_outlined), text: 'X-ray'),
            Tab(icon: Icon(Icons.medical_services_outlined), text: 'CT'),
            Tab(icon: Icon(Icons.privacy_tip_outlined), text: 'Privacy'),
          ],
        ),
        body: Column(
          children: [
            if (_error != null) ErrorBanner(message: _error!, onRetry: _load),
            Expanded(
              child: _loading && _doctors.isEmpty
                  ? const LoadingState(message: 'Loading your care dashboard')
                  : TabBarView(
                      controller: _tabController,
                      children: [
                        _buildDirectory(),
                        _buildRequests(),
                        _buildConnections(),
                        _buildAppointments(),
                        _buildMedicalRecords(),
                        XrayScreeningScreen(
                          api: _xrayApi,
                          token: widget.token,
                          selfPatientId: widget.user['id']?.toString(),
                          selfPatientName: widget.user['full_name']?.toString(),
                        ),
                        CtScreeningScreen(
                          api: _ctApi,
                          token: widget.token,
                          selfPatientId: widget.user['id']?.toString(),
                          selfPatientName: widget.user['full_name']?.toString(),
                        ),
                        PrivacyRequestScreen(
                          api: widget.api,
                          token: widget.token,
                        ),
                      ],
                    ),
            ),
          ],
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
          const IntroPanel(
            icon: Icons.health_and_safety_outlined,
            eyebrow: 'CARE, CONNECTED',
            title: 'Find care that fits you',
            subtitle:
                'Connect with verified doctors and keep your care team close.',
          ),
          const SizedBox(height: 12),
          Card(
            child: ListTile(
              onTap: _openCareNavigator,
              leading: CircleAvatar(
                backgroundColor: Theme.of(context).colorScheme.primaryContainer,
                foregroundColor: Theme.of(context).colorScheme.primary,
                child: const Icon(Icons.auto_awesome_rounded),
              ),
              title: const Text(
                'Ask the AI Care Navigator',
                style: TextStyle(fontWeight: FontWeight.w700),
              ),
              subtitle: const Text(
                'Get help finding app features and care workflows',
              ),
              trailing: const Icon(Icons.chevron_right_rounded),
            ),
          ),
          const SizedBox(height: 12),
          DropdownButtonFormField<int?>(
            initialValue: _availableWeekday,
            decoration: const InputDecoration(labelText: 'Availability'),
            items: const [
              DropdownMenuItem<int?>(value: null, child: Text('Any day')),
              DropdownMenuItem<int?>(value: 0, child: Text('Monday')),
              DropdownMenuItem<int?>(value: 1, child: Text('Tuesday')),
              DropdownMenuItem<int?>(value: 2, child: Text('Wednesday')),
              DropdownMenuItem<int?>(value: 3, child: Text('Thursday')),
              DropdownMenuItem<int?>(value: 4, child: Text('Friday')),
              DropdownMenuItem<int?>(value: 5, child: Text('Saturday')),
              DropdownMenuItem<int?>(value: 6, child: Text('Sunday')),
            ],
            onChanged: (value) => setState(() => _availableWeekday = value),
          ),
          const SizedBox(height: 8),
          DropdownButtonFormField<String?>(
            initialValue: _availableAt,
            decoration: const InputDecoration(
              labelText: 'Open at this local time',
            ),
            items: const [
              DropdownMenuItem<String?>(value: null, child: Text('Any time')),
              DropdownMenuItem<String?>(value: '09:00', child: Text('09:00')),
              DropdownMenuItem<String?>(value: '10:00', child: Text('10:00')),
              DropdownMenuItem<String?>(value: '12:00', child: Text('12:00')),
              DropdownMenuItem<String?>(value: '14:00', child: Text('14:00')),
              DropdownMenuItem<String?>(value: '16:00', child: Text('16:00')),
              DropdownMenuItem<String?>(value: '18:00', child: Text('18:00')),
            ],
            onChanged: (value) => setState(() => _availableAt = value),
          ),
          Align(
            alignment: Alignment.centerRight,
            child: TextButton.icon(
              onPressed: _load,
              icon: const Icon(Icons.filter_alt_outlined),
              label: const Text('Apply availability filter'),
            ),
          ),
          const SizedBox(height: 20),
          TextField(
            controller: _search,
            textInputAction: TextInputAction.search,
            onSubmitted: (_) => _load(),
            decoration: InputDecoration(
              hintText: 'Search by name or specialty (e.g. heart doctor)',
              prefixIcon: const Icon(Icons.search_rounded),
              suffixIcon: IconButton(
                tooltip: 'Search',
                onPressed: _load,
                icon: const Icon(Icons.arrow_forward_rounded),
              ),
            ),
          ),
          const SizedBox(height: 10),
          TextField(
            controller: _regionFilter,
            textInputAction: TextInputAction.search,
            onSubmitted: (_) => _load(),
            decoration: InputDecoration(
              hintText: 'Filter by region (e.g. Maharashtra, India)',
              prefixIcon: const Icon(Icons.location_on_outlined),
              suffixIcon: _regionFilter.text.isEmpty
                  ? null
                  : IconButton(
                      tooltip: 'Clear region',
                      onPressed: () {
                        setState(() => _regionFilter.clear());
                        _load();
                      },
                      icon: const Icon(Icons.close_rounded),
                    ),
            ),
          ),
          const SizedBox(height: 12),
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(
              children: _specialties.map((specialty) {
                final isSelected = _selectedSpecialty == specialty;
                return Padding(
                  padding: const EdgeInsets.only(right: 8),
                  child: FilterChip(
                    label: Text(specialty),
                    selected: isSelected,
                    onSelected: (selected) {
                      setState(() {
                        _selectedSpecialty = selected ? specialty : 'All';
                      });
                    },
                  ),
                );
              }).toList(),
            ),
          ),
          const SizedBox(height: 16),
          const SectionHeading(
            title: 'Verified doctors',
            subtitle: 'Credentials reviewed by our team. Directory cards show only the doctor’s name, verified specialty, and optional professional bio.',
          ),
          const SizedBox(height: 12),
          if (_filteredDoctors.isEmpty)
            const EmptyCard(
              icon: Icons.medical_services_outlined,
              title: 'No doctors found',
              subtitle: 'Try another name or check back later.',
            )
          else
            ..._filteredDoctors.asMap().entries.map((entry) {
              final doctor = entry.value;
              final id = doctor['doctor_id'] as String;
              final photoUrl = doctor['photo_url'] as String?;
              final status = latest[id]?['status'] as String?;
              final hasActive = status == 'pending' || status == 'accepted';
              return EntranceAnimation(
                index: entry.key,
                child: Card(
                  clipBehavior: Clip.antiAlias,
                  margin: const EdgeInsets.only(bottom: 11),
                  child: InkWell(
                    onTap: () {
                      final activeConn = _connections.firstWhere(
                        (c) => c['doctor_id'] == id,
                        orElse: () => const {},
                      );
                      showDoctorProfileModal(
                        context: context,
                        doctor: doctor,
                        connectionStatus: status,
                        onRequestConnection: hasActive
                            ? null
                            : () => _requestConnection(id),
                        onBookAppointment: activeConn.isNotEmpty
                            ? () => _scheduleAppointment(activeConn)
                            : null,
                        onOpenChat: activeConn.isNotEmpty
                            ? () => _openChat(activeConn)
                            : null,
                      );
                    },
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Row(
                      children: [
                        ProfilePhotoAvatar(
                          userId: id,
                          imageUrl: photoUrl,
                          radius: 25,
                          fallbackLabel: firstCharacter(
                            doctor['name'] as String,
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
                                  color: Theme.of(context)
                                      .colorScheme
                                      .onSurfaceVariant,
                                  fontSize: 13,
                                ),
                              ),
                              if ((doctor['bio'] as String?)
                                      ?.trim()
                                      .isNotEmpty ==
                                  true) ...[
                                const SizedBox(height: 6),
                                Text(
                                  doctor['bio'] as String,
                                  maxLines: 2,
                                  overflow: TextOverflow.ellipsis,
                                  style: TextStyle(
                                    color: Theme.of(context)
                                        .colorScheme
                                        .onSurfaceVariant,
                                    fontSize: 12,
                                  ),
                                ),
                              ],
                              const SizedBox(height: 6),
                              const VerifiedLabel(),
                              if ((doctor['review_count'] as int? ?? 0) >
                                  0) ...[
                                const SizedBox(height: 5),
                                Text(
                                  '★ ${(doctor['average_rating'] as num).toStringAsFixed(1)} · ${doctor['review_count']} reviews',
                                  style: TextStyle(
                                    color: Theme.of(context)
                                        .colorScheme
                                        .onSurfaceVariant,
                                    fontSize: 12,
                                    fontWeight: FontWeight.w600,
                                  ),
                                ),
                              ],
                            ],
                          ),
                        ),
                        const SizedBox(width: 10),
                        if (hasActive)
                          StatusChip(status: status!)
                        else
                          FilledButton.tonal(
                            style: FilledButton.styleFrom(
                              minimumSize: const Size(
                                MedConnectTokens.touchTarget,
                                MedConnectTokens.touchTarget,
                              ),
                              padding: const EdgeInsets.symmetric(
                                horizontal: 13,
                              ),
                            ),
                            onPressed: _busyId == id
                                ? null
                                : () => _requestConnection(id),
                            child: ButtonLabel(
                              label: status == null ? 'Request' : 'Again',
                              busy: _busyId == id,
                              color: Theme.of(context).colorScheme.primary,
                            ),
                          ),
                      ],
                    ),
                  ),
                ),
              ),
            );
          }),
          if (_hasMoreDoctors)
            _loadOlderButton(_loadingMoreDoctors, _loadMoreDoctors),
        ],
      ),
    );
  }

  Widget _buildRequests() => RefreshIndicator(
    onRefresh: _load,
    child: ListView(
      padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
      children: [
        const SectionHeading(
          title: 'Your requests',
          subtitle: 'Track the status of your care connections',
        ),
        const SizedBox(height: 16),
        OutlinedButton.icon(
          onPressed: _openRequestCategoryHelper,
          icon: const Icon(Icons.auto_awesome),
          label: const Text('Sort a support request'),
        ),
        const SizedBox(height: 12),
        const SectionHeading(
          title: 'Support request status',
          subtitle: 'Categories you submitted for the care team to review',
        ),
        const SizedBox(height: 8),
        if (_coordinationRequests.isEmpty)
          const EmptyCard(
            icon: Icons.support_agent,
            title: 'No support requests submitted',
            subtitle: 'Use “Sort a support request” to start one.',
          )
        else
          ..._coordinationRequests.map((request) => Card(
                margin: const EdgeInsets.only(bottom: 8),
                child: ListTile(
                  leading: const CircleAvatar(child: Icon(Icons.support_agent)),
                  title: Text(_coordinationCategoryLabel(request['category'] as String)),
                  subtitle: Text('Submitted ${formatDateLabel(request['created_at'] as String)}'),
                  trailing: StatusChip(status: request['status'] as String),
                ),
              )),
        const SizedBox(height: 16),
        if (_requests.isEmpty)
          const EmptyCard(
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
                  '${request['specialty']} · Sent ${formatDateLabel(request['requested_at'])}',
                ),
                leading: const CircleAvatar(child: Icon(Icons.person_outline)),
                trailing: requestCanBeWithdrawn(request['status'] as String)
                    ? TextButton(
                        onPressed: _busyId == request['id']
                            ? null
                            : () => _revoke(request['id'] as String),
                        child: Text(
                          _busyId == request['id'] ? 'Saving…' : 'Withdraw',
                        ),
                      )
                    : StatusChip(status: request['status'] as String),
              ),
            ),
          ),
        if (_hasMoreRequests)
          _loadOlderButton(_loadingMoreRequests, _loadMoreRequests),
      ],
    ),
  );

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

  Widget _buildConnections() => RefreshIndicator(
    onRefresh: _load,
    child: ListView(
      padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
      children: [
        const SectionHeading(
          title: 'Connected doctors',
          subtitle: 'Your active care team',
        ),
        const SizedBox(height: 16),
        if (_connections.isEmpty)
          const EmptyCard(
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
        if (_hasMoreConnections)
          _loadOlderButton(_loadingMoreConnections, _loadMoreConnections),
      ],
    ),
  );

  Widget _buildAppointments() => RefreshIndicator(
    onRefresh: _load,
    child: ListView(
      padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
      children: [
        const SectionHeading(
          title: 'Your appointments',
          subtitle: 'Requests and confirmed visits with your care team',
        ),
        const SizedBox(height: 16),
        if (_nextConfirmedAppointment != null)
          UpcomingAppointmentBanner(
            appointment: _nextConfirmedAppointment!,
            onJoinVideoCall: () => _joinVideoCall(_nextConfirmedAppointment!),
            onReschedule: () =>
                _rescheduleAppointment(_nextConfirmedAppointment!),
          ),
        if (_appointments.isEmpty)
          const EmptyCard(
            icon: Icons.calendar_month_outlined,
            title: 'No appointments yet',
            subtitle: 'Request a 60-minute visit from a connected doctor.',
          )
        else ...[
          if (_appointments.any(
            (item) =>
                item['status'] == 'cancelled' || item['status'] == 'declined',
          ))
            Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: Align(
                alignment: Alignment.centerLeft,
                child: FilterChip(
                  label: Text(
                    _showCancelledAppointments
                        ? 'Hide cancelled'
                        : 'Show cancelled',
                  ),
                  selected: _showCancelledAppointments,
                  onSelected: (value) =>
                      setState(() => _showCancelledAppointments = value),
                ),
              ),
            ),
          ..._appointments
              .where(
                (item) =>
                    item['id'] != _nextConfirmedAppointment?['id'] &&
                    (_showCancelledAppointments ||
                        (item['status'] != 'cancelled' &&
                            item['status'] != 'declined')),
              )
              .toList()
              .asMap()
              .entries
              .map((entry) {
            final appointment = entry.value;
            final status = appointment['status'] as String;
            final isConfirmed = status == 'confirmed';
            final isPending = status == 'pending';
            final hasProposed = appointment['proposed_starts_at'] != null;
            final isOtherProposal = hasProposed &&
                appointment['reschedule_requested_by_user_id'] !=
                    widget.user['id'];
            final isMyProposal = hasProposed &&
                appointment['reschedule_requested_by_user_id'] ==
                    widget.user['id'];
            final isPast = isConfirmed &&
                DateTime.parse(appointment['ends_at'] as String)
                    .isBefore(DateTime.now());
            final hasActions = isConfirmed || isPending || hasProposed;

            return EntranceAnimation(
              index: entry.key,
              child: Card(
                margin: const EdgeInsets.only(bottom: 12),
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          CircleAvatar(
                            radius: 22,
                            backgroundColor:
                                MedConnectTokens.brand.withValues(alpha: 0.16),
                            child: const Icon(
                              Icons.medical_services_outlined,
                              color: MedConnectTokens.brand,
                              size: 20,
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  appointment['doctor_name'] as String,
                                  style: Theme.of(context)
                                      .textTheme
                                      .titleMedium
                                      ?.copyWith(fontWeight: FontWeight.w700),
                                ),
                                const SizedBox(height: 2),
                                Text(
                                  appointment['specialty'] as String,
                                  style: Theme.of(context)
                                      .textTheme
                                      .bodySmall
                                      ?.copyWith(
                                        color: Theme.of(context)
                                            .colorScheme
                                            .onSurfaceVariant,
                                      ),
                                ),
                              ],
                            ),
                          ),
                          const SizedBox(width: 8),
                          StatusChip(status: status),
                        ],
                      ),
                      const SizedBox(height: 12),
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 10,
                          vertical: 8,
                        ),
                        decoration: BoxDecoration(
                          color: Theme.of(context)
                              .colorScheme
                              .surfaceContainerHighest
                              .withValues(alpha: 0.35),
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(
                              Icons.schedule_outlined,
                              size: 15,
                              color: Theme.of(context)
                                  .colorScheme
                                  .onSurfaceVariant,
                            ),
                            const SizedBox(width: 6),
                            Flexible(
                              child: Text(
                                formatAppointmentTime(
                                  appointment['starts_at'] as String,
                                ),
                                style: Theme.of(context)
                                    .textTheme
                                    .bodySmall
                                    ?.copyWith(fontWeight: FontWeight.w600),
                              ),
                            ),
                          ],
                        ),
                      ),
                      if (isOtherProposal) ...[
                        const SizedBox(height: 12),
                        Container(
                          width: double.infinity,
                          padding: const EdgeInsets.all(12),
                          decoration: BoxDecoration(
                            color: MedConnectTokens.brand.withValues(alpha: 0.1),
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(
                              color: MedConnectTokens.brand
                                  .withValues(alpha: 0.3),
                            ),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'Proposed time: ${formatAppointmentTime(appointment['proposed_starts_at'] as String)}',
                                style: Theme.of(context)
                                    .textTheme
                                    .bodySmall
                                    ?.copyWith(fontWeight: FontWeight.w600),
                              ),
                              const SizedBox(height: 8),
                              Wrap(
                                spacing: 8,
                                runSpacing: 8,
                                children: [
                                  OutlinedButton(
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
                                ],
                              ),
                            ],
                          ),
                        ),
                      ],
                      if (isMyProposal) ...[
                        const SizedBox(height: 10),
                        Text(
                          'Waiting for the other participant to respond.',
                          style: Theme.of(context)
                              .textTheme
                              .bodySmall
                              ?.copyWith(
                                color: Theme.of(context)
                                    .colorScheme
                                    .onSurfaceVariant,
                              ),
                        ),
                      ],
                      if (hasActions) ...[
                        const Divider(height: 24),
                        if (isConfirmed) ...[
                          SizedBox(
                            width: double.infinity,
                            child: FilledButton.icon(
                              onPressed: () => _joinVideoCall(appointment),
                              icon: const Icon(Icons.video_call_outlined),
                              label: const Text('Join video call'),
                            ),
                          ),
                          const SizedBox(height: 8),
                        ],
                        Wrap(
                          spacing: 8,
                          runSpacing: 8,
                          children: [
                            if (isConfirmed && !hasProposed)
                              OutlinedButton.icon(
                                onPressed: () =>
                                    _rescheduleAppointment(appointment),
                                icon: const Icon(
                                  Icons.edit_calendar_outlined,
                                  size: 16,
                                ),
                                label: const Text('Request new time'),
                              ),
                            if (isPast)
                              OutlinedButton.icon(
                                onPressed: () => _leaveAppointmentFeedback(
                                  appointment['id'] as String,
                                ),
                                icon: const Icon(Icons.star_outline, size: 16),
                                label: const Text('Leave feedback'),
                              ),
                            if (isPending || isConfirmed)
                              TextButton.icon(
                                onPressed: _busyId == appointment['id']
                                    ? null
                                    : () => _cancelAppointment(
                                        appointment['id'] as String,
                                        appointment,
                                      ),
                                style: TextButton.styleFrom(
                                  foregroundColor:
                                      Theme.of(context).colorScheme.error,
                                ),
                                icon: const Icon(
                                  Icons.cancel_outlined,
                                  size: 16,
                                ),
                                label: Text(
                                  _busyId == appointment['id']
                                      ? 'Saving…'
                                      : 'Cancel appointment',
                                ),
                              ),
                          ],
                        ),
                      ],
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

  Widget _buildMedicalRecords() => RefreshIndicator(
    onRefresh: _load,
    child: ListView(
      padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
      children: [
        const RecordsHero(),
        const SizedBox(height: 18),
        const SectionHeading(
          title: 'Your health records',
          subtitle: 'Keep short notes about visits, tests, and prescriptions',
        ),
        const SizedBox(height: 10),
        VitalsTrackerCard(
          api: widget.api,
          token: widget.token,
          patientId: widget.user['id'] as String,
        ),
        if (_approvedSummaries.isNotEmpty) ...[
          const SizedBox(height: 16),
          const SectionHeading(
            title: 'Doctor-approved summaries',
            subtitle: 'Visit summaries reviewed and signed by your doctor',
          ),
          const SizedBox(height: 8),
          ..._approvedSummaries.map((item) {
            final symptoms = item['symptoms'] is List
                ? (item['symptoms'] as List).join(', ')
                : '';
            return Card(
              margin: const EdgeInsets.only(bottom: 10),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            item['chief_complaint']?.toString() ??
                                'Consultation summary',
                            style: const TextStyle(
                              fontWeight: FontWeight.bold,
                              fontSize: 14,
                            ),
                          ),
                        ),
                        const Icon(
                          Icons.verified_outlined,
                          size: 16,
                          color: MedConnectTokens.brand,
                        ),
                      ],
                    ),
                    if (symptoms.isNotEmpty) ...[
                      const SizedBox(height: 4),
                      Text('Symptoms: $symptoms'),
                    ],
                    if ((item['medical_history_summary']?.toString() ?? '')
                        .trim()
                        .isNotEmpty) ...[
                      const SizedBox(height: 4),
                      Text('Summary: ${item['medical_history_summary']}'),
                    ],
                    if ((item['assessment']?.toString() ?? '')
                        .trim()
                        .isNotEmpty) ...[
                      const SizedBox(height: 4),
                      Text('Assessment: ${item['assessment']}'),
                    ],
                    if ((item['plan']?.toString() ?? '').trim().isNotEmpty) ...[
                      const SizedBox(height: 4),
                      Text('Plan: ${item['plan']}'),
                    ],
                    if ((item['doctor_notes']?.toString() ?? '')
                        .trim()
                        .isNotEmpty) ...[
                      const SizedBox(height: 4),
                      Text('Doctor Notes: ${item['doctor_notes']}'),
                    ],
                  ],
                ),
              ),
            );
          }),
        ],
        Text(
          'Doctors can view these records while they are connected to your care.',
          style: TextStyle(
            color: Theme.of(context).colorScheme.onSurfaceVariant,
            height: 1.4,
          ),
        ),
        const SizedBox(height: 16),
        FilledButton.icon(
          onPressed: _busyId == 'medical-record' ? null : _addMedicalRecord,
          icon: const Icon(Icons.add_rounded),
          label: ButtonLabel(
            label: 'Add a record',
            busy: _busyId == 'medical-record',
          ),
        ),
        const SizedBox(height: 10),
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          child: Row(
            children: [
              ActionChip(
                avatar: const Icon(
                  Icons.auto_awesome,
                  size: 16,
                  color: MedConnectTokens.brand,
                ),
                label: const Text('AI Smart Intake'),
                onPressed: () {
                  showDialog(
                    context: context,
                    builder: (_) => SmartIntakeModal(
                      api: widget.api,
                      token: widget.token,
                      onRecordSaved: _load,
                    ),
                  );
                },
              ),
              const SizedBox(width: 8),
              ActionChip(
                avatar: const Icon(
                  Icons.timeline,
                  size: 16,
                  color: MedConnectTokens.brand,
                ),
                label: const Text('Medical Timeline'),
                onPressed: () {
                  showDialog(
                    context: context,
                    builder: (_) => MedicalTimelineModal(
                      api: widget.api,
                      token: widget.token,
                      patientId: widget.user['id'] as String? ?? '',
                    ),
                  );
                },
              ),
              const SizedBox(width: 8),
              ActionChip(
                avatar: const Icon(
                  Icons.document_scanner_outlined,
                  size: 16,
                  color: MedConnectTokens.brand,
                ),
                label: const Text('Lab Report OCR'),
                onPressed: () {
                  showDialog(
                    context: context,
                    builder: (_) => LabReportOcrModal(
                      api: widget.api,
                      token: widget.token,
                      onRecordSaved: _load,
                    ),
                  );
                },
              ),
              const SizedBox(width: 8),
              ActionChip(
                avatar: const Icon(
                  Icons.medication_liquid_outlined,
                  size: 16,
                  color: MedConnectTokens.brand,
                ),
                label: const Text('Medication Safety'),
                onPressed: () {
                  showDialog(
                    context: context,
                    builder: (_) => MedicationSafetyModal(
                      api: widget.api,
                      token: widget.token,
                    ),
                  );
                },
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),
        if (_medicalRecords.isEmpty)
          const EmptyCard(
            icon: Icons.folder_open_outlined,
            title: 'No records yet',
            subtitle: 'Add a visit note, lab result, or prescription summary.',
          )
        else
          ..._medicalRecords.map(
            (record) => MedicalRecordCard(
              record: record,
              api: widget.api,
              token: widget.token,
              allowUpload: true,
            ),
          ),
        if (_hasMoreMedicalRecords)
          Align(
            alignment: Alignment.center,
            child: TextButton.icon(
              onPressed: _loadingMoreMedicalRecords
                  ? null
                  : _loadMoreMedicalRecords,
              icon: _loadingMoreMedicalRecords
                  ? const SizedBox.square(
                      dimension: 16,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.expand_more_rounded),
              label: Text(
                _loadingMoreMedicalRecords ? 'Loading…' : 'Load older records',
              ),
            ),
          ),
        const SizedBox(height: 18),
        const Divider(height: 1),
        const SizedBox(height: 18),
        const SectionHeading(
          title: 'Your medications',
          subtitle: 'Prescription details shared by your connected doctors',
        ),
        const SizedBox(height: 16),
        if (_prescriptions.isEmpty)
          const EmptyCard(
            icon: Icons.medication_outlined,
            title: 'No prescriptions yet',
            subtitle: 'New prescriptions from your care team will appear here.',
          )
        else
          ..._prescriptions.map(
            (prescription) => PrescriptionCard(prescription: prescription),
          ),
        if (_hasMorePrescriptions)
          _loadOlderButton(_loadingMorePrescriptions, _loadMorePrescriptions),
      ],
    ),
  );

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

class _ConfirmAppointmentDialog extends StatefulWidget {
  const _ConfirmAppointmentDialog({
    required this.doctorName,
    required this.formattedTime,
    this.initialPriority = 'standard',
  });

  final String doctorName;
  final String formattedTime;
  final String initialPriority;

  @override
  State<_ConfirmAppointmentDialog> createState() =>
      _ConfirmAppointmentDialogState();
}

class _ConfirmAppointmentDialogState extends State<_ConfirmAppointmentDialog> {
  final _reasonController = TextEditingController();
  late String _priorityOption = widget.initialPriority;

  @override
  void dispose() {
    _reasonController.dispose();
    super.dispose();
  }

  String _composeReason() {
    final text = _reasonController.text.trim();
    if (_priorityOption == 'urgent') {
      return text.isEmpty
          ? '[URGENT] Urgent consultation requested'
          : '[URGENT] $text';
    }
    if (_priorityOption == 'other') {
      return text.isEmpty ? 'Other consultation' : '[OTHER] $text';
    }
    return text;
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Confirm appointment'),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Request a visit with ${widget.doctorName} on ${widget.formattedTime}.',
            ),
            const SizedBox(height: 12),
            Text(
              'Visit priority',
              style: Theme.of(context).textTheme.labelMedium,
            ),
            const SizedBox(height: 6),
            Wrap(
              spacing: 8,
              runSpacing: 6,
              children: [
                ChoiceChip(
                  label: const Text('Standard'),
                  selected: _priorityOption == 'standard',
                  onSelected: (_) =>
                      setState(() => _priorityOption = 'standard'),
                ),
                ChoiceChip(
                  label: const Text('Urgent'),
                  selected: _priorityOption == 'urgent',
                  onSelected: (_) =>
                      setState(() => _priorityOption = 'urgent'),
                ),
                ChoiceChip(
                  label: const Text('Other'),
                  selected: _priorityOption == 'other',
                  onSelected: (_) => setState(() => _priorityOption = 'other'),
                ),
              ],
            ),
            if (_priorityOption == 'urgent') ...[
              const SizedBox(height: 8),
              Text(
                'For chest pain, severe bleeding, or breathing trouble, seek emergency care immediately.',
                style: TextStyle(
                  fontSize: 12,
                  color: Theme.of(context).colorScheme.error,
                ),
              ),
            ],
            const SizedBox(height: 12),
            TextField(
              key: const Key('appointment-reason-field'),
              controller: _reasonController,
              maxLines: 3,
              minLines: 2,
              maxLength: 500,
              decoration: InputDecoration(
                labelText: _priorityOption == 'urgent'
                    ? 'Describe urgent symptoms'
                    : _priorityOption == 'other'
                    ? 'Specify reason for visit'
                    : 'Reason for visit (optional)',
                hintText: 'Briefly describe your symptoms or reason…',
                border: const OutlineInputBorder(),
                alignLabelWithHint: true,
              ),
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: () => Navigator.pop(context, _composeReason()),
          child: const Text('Request appointment'),
        ),
      ],
    );
  }
}

class _FeedbackDialog extends StatefulWidget {
  const _FeedbackDialog({required this.appointmentId});

  final String appointmentId;

  @override
  State<_FeedbackDialog> createState() => _FeedbackDialogState();
}

class _FeedbackDialogState extends State<_FeedbackDialog> {
  final _comment = TextEditingController();
  int _rating = 5;

  @override
  void dispose() {
    _comment.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Share appointment feedback'),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            DropdownButtonFormField<int>(
              initialValue: _rating,
              decoration: const InputDecoration(labelText: 'Rating'),
              items: List.generate(
                5,
                (i) => DropdownMenuItem(
                  value: i + 1,
                  child: Text('${i + 1} ${i == 0 ? 'star' : 'stars'}'),
                ),
              ),
              onChanged: (value) => setState(() => _rating = value ?? 5),
            ),
            TextField(
              controller: _comment,
              maxLength: 1000,
              maxLines: 3,
              decoration: const InputDecoration(
                labelText: 'Comment (optional)',
              ),
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: () => Navigator.pop(context, {
            'appointment_id': widget.appointmentId,
            'rating': _rating,
            'comment': _comment.text.trim().isEmpty
                ? null
                : _comment.text.trim(),
          }),
          child: const Text('Submit'),
        ),
      ],
    );
  }
}

class _AddMedicalRecordDialog extends StatefulWidget {
  const _AddMedicalRecordDialog();

  @override
  State<_AddMedicalRecordDialog> createState() =>
      _AddMedicalRecordDialogState();
}

class _AddMedicalRecordDialogState extends State<_AddMedicalRecordDialog> {
  final _titleController = TextEditingController();
  final _notesController = TextEditingController();
  final _formKey = GlobalKey<FormState>();
  String _category = 'visit_summary';
  DateTime _recordedOn = DateTime.now();

  @override
  void dispose() {
    _titleController.dispose();
    _notesController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Add a health record'),
      content: SingleChildScrollView(
        child: Form(
          key: _formKey,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextFormField(
                controller: _titleController,
                maxLength: 160,
                decoration: const InputDecoration(labelText: 'Title'),
                validator: (value) => value == null || value.trim().isEmpty
                    ? 'Enter a title.'
                    : null,
              ),
              const SizedBox(height: 10),
              DropdownButtonFormField<String>(
                initialValue: _category,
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
                  DropdownMenuItem(value: 'imaging', child: Text('Imaging')),
                  DropdownMenuItem(value: 'other', child: Text('Other')),
                ],
                onChanged: (value) {
                  if (value != null) setState(() => _category = value);
                },
              ),
              const SizedBox(height: 10),
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton.icon(
                  onPressed: () async {
                    final picked = await showDatePicker(
                      context: context,
                      initialDate: _recordedOn,
                      firstDate: DateTime(1900),
                      lastDate: DateTime.now(),
                    );
                    if (picked != null && mounted) {
                      setState(() => _recordedOn = picked);
                    }
                  },
                  icon: const Icon(Icons.calendar_today_outlined),
                  label: Text(
                    'Date: ${formatDateLabel(_recordedOn.toIso8601String())}',
                  ),
                ),
              ),
              TextFormField(
                controller: _notesController,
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
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: () {
            if (!_formKey.currentState!.validate()) return;
            final date = _recordedOn;
            Navigator.of(context).pop({
              'title': _titleController.text.trim(),
              'category': _category,
              'recorded_on':
                  '${date.year.toString().padLeft(4, '0')}-${date.month.toString().padLeft(2, '0')}-${date.day.toString().padLeft(2, '0')}',
              'notes': _notesController.text.trim().isEmpty
                  ? null
                  : _notesController.text.trim(),
            });
          },
          child: const Text('Save record'),
        ),
      ],
    );
  }
}
