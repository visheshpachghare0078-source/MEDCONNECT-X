import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';
import '../../widgets/medical_record_card.dart';
import '../../widgets/shared_widgets.dart';
import '../patient/lab_report_ocr_modal.dart';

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
  bool _savingSummary = false;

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

  Future<void> _addVisitSummary() async {
    try {
      final result = await widget.api.get(
        'appointments',
        token: widget.token,
        query: {'limit': 100},
      );
      final now = DateTime.now();
      final visits = (result as List)
          .map((row) => Map<String, dynamic>.from(row as Map))
          .where(
            (visit) =>
                visit['connection_id'] == widget.connectionId &&
                visit['status'] == 'confirmed' &&
                DateTime.parse(visit['ends_at'] as String).isBefore(now),
          )
          .toList();
      if (!mounted) return;
      if (visits.isEmpty) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text(
              'No completed confirmed appointments are available for a summary.',
            ),
          ),
        );
        return;
      }
      Map<String, dynamic>? selected = visits.first;
      final title = TextEditingController(text: 'Visit summary');
      final notes = TextEditingController();
      final payload = await showDialog<Map<String, dynamic>>(
        context: context,
        builder: (context) => StatefulBuilder(
          builder: (context, refresh) => AlertDialog(
            title: const Text('Share a visit summary'),
            content: SizedBox(
              width: 440,
              child: SingleChildScrollView(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    DropdownButtonFormField<Map<String, dynamic>>(
                      initialValue: selected,
                      decoration: const InputDecoration(
                        labelText: 'Completed appointment',
                      ),
                      items: visits
                          .map(
                            (visit) => DropdownMenuItem(
                              value: visit,
                              child: Text('${visit['starts_at']}'),
                            ),
                          )
                          .toList(),
                      onChanged: (value) => refresh(() => selected = value),
                    ),
                    TextField(
                      controller: title,
                      maxLength: 160,
                      decoration: const InputDecoration(labelText: 'Title'),
                    ),
                    TextField(
                      controller: notes,
                      minLines: 4,
                      maxLines: 8,
                      maxLength: 4000,
                      decoration: const InputDecoration(
                        labelText: 'Summary and follow-up instructions',
                      ),
                    ),
                  ],
                ),
              ),
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.pop(context),
                child: const Text('Cancel'),
              ),
              FilledButton(
                onPressed: () {
                  if (notes.text.trim().isEmpty) {
                    return;
                  }
                  Navigator.pop(context, {
                    'appointment_id': selected!['id'],
                    'title': title.text.trim(),
                    'notes': notes.text.trim(),
                  });
                },
                child: const Text('Share with patient'),
              ),
            ],
          ),
        ),
      );
      title.dispose();
      notes.dispose();
      if (payload == null) {
        return;
      }
      setState(() => _savingSummary = true);
      await widget.api.post(
        'connections/${widget.connectionId}/visit-summaries',
        token: widget.token,
        body: payload,
      );
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Visit summary shared with the patient.'),
          ),
        );
      }
      await _load();
    } on ApiException catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(error.message)));
      }
    } finally {
      if (mounted) setState(() => _savingSummary = false);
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
              : ListView(
                  padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
                  children: [
                    const SectionHeading(
                      title: 'Patient health records',
                      subtitle: 'Shared while this care connection is active',
                    ),
                    const SizedBox(height: 10),
                    Row(
                      children: [
                        Expanded(
                          child: FilledButton.icon(
                            onPressed: _savingSummary ? null : _addVisitSummary,
                            icon: _savingSummary
                                ? const SizedBox.square(
                                    dimension: 16,
                                    child: CircularProgressIndicator(strokeWidth: 2),
                                  )
                                : const Icon(Icons.note_add_outlined),
                            label: const Text('Share a visit summary'),
                          ),
                        ),
                        const SizedBox(width: 8),
                        IconButton.filledTonal(
                          tooltip: 'AI Lab Report OCR Scanner',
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
                          icon: const Icon(Icons.document_scanner_outlined),
                        ),
                      ],
                    ),
                    const SizedBox(height: 16),
                    if (_records.isEmpty)
                      const EmptyCard(
                        icon: Icons.folder_open_outlined,
                        title: 'No records shared',
                        subtitle: 'Share a visit summary or add a document after a visit.',
                      ),
                    ..._records.map(
                      (record) => MedicalRecordCard(
                        record: record,
                        api: widget.api,
                        token: widget.token,
                        allowUpload: true,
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
