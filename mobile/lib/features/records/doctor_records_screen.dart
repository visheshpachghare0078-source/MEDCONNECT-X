import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';
import '../../widgets/medical_record_card.dart';
import '../../widgets/shared_widgets.dart';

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
  bool _loadingMore = false;
  bool _hasMore = false;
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
        query: {'limit': 50},
      );
      if (!mounted) return;
      setState(() {
        _records = (result as List)
            .map((item) => Map<String, dynamic>.from(item as Map))
            .toList();
        _hasMore = _records.length == 50;
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to load patient records.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _loadMore() async {
    if (_loadingMore || !_hasMore || _records.isEmpty) return;
    final oldest = _records.last;
    setState(() => _loadingMore = true);
    try {
      final result = await widget.api.get(
        'connections/${widget.connectionId}/medical-records',
        token: widget.token,
        query: {
          'limit': 50,
          'before_recorded_on': oldest['recorded_on'],
          'before_created_at': oldest['created_at'],
          'before_record_id': oldest['id'],
        },
      );
      if (!mounted) return;
      final page = (result as List)
          .map((item) => Map<String, dynamic>.from(item as Map))
          .toList();
      setState(() {
        _records = [..._records, ...page];
        _hasMore = page.length == 50;
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _loadingMore = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text('${widget.patientName}’s records')),
    body: Column(
      children: [
        if (_error != null) ErrorBanner(message: _error!, onRetry: _load),
        Expanded(
          child: _loading
              ? const LoadingState(message: 'Loading patient records')
              : _records.isEmpty
              ? const Center(
                  child: Padding(
                    padding: EdgeInsets.all(24),
                    child: EmptyCard(
                      icon: Icons.folder_open_outlined,
                      title: 'No records shared',
                      subtitle: 'This patient has not added any records yet.',
                    ),
                  ),
                )
              : ListView(
                  padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
                  children: [
                    const SectionHeading(
                      title: 'Patient health records',
                      subtitle: 'Shared while this care connection is active',
                    ),
                    const SizedBox(height: 16),
                    ..._records.map(
                      (record) => MedicalRecordCard(
                        record: record,
                        api: widget.api,
                        token: widget.token,
                      ),
                    ),
                    if (_hasMore)
                      Center(
                        child: TextButton.icon(
                          onPressed: _loadingMore ? null : _loadMore,
                          icon: _loadingMore
                              ? const SizedBox.square(
                                  dimension: 16,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                  ),
                                )
                              : const Icon(Icons.expand_more_rounded),
                          label: Text(
                            _loadingMore ? 'Loading…' : 'Load older records',
                          ),
                        ),
                      ),
                  ],
                ),
        ),
      ],
    ),
  );
}
