import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';
import '../../widgets/prescription_card.dart';
import '../../widgets/shared_widgets.dart';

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
  bool _hasMore = false;
  bool _loadingMore = false;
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
        query: {'limit': 50},
      );
      if (!mounted) return;
      setState(() {
        _prescriptions = (result as List)
            .map((item) => Map<String, dynamic>.from(item as Map))
            .toList();
        _hasMore = _prescriptions.length == 50;
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to load prescriptions.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _loadMore() async {
    if (_loadingMore || !_hasMore || _prescriptions.isEmpty) return;
    final oldest = _prescriptions.last;
    setState(() => _loadingMore = true);
    try {
      final result = await widget.api.get(
        'connections/${widget.connectionId}/prescriptions',
        token: widget.token,
        query: {
          'limit': 50,
          'before_created_at': oldest['created_at'],
          'before_prescription_id': oldest['id'],
        },
      );
      if (!mounted) return;
      final page = (result as List)
          .map((item) => Map<String, dynamic>.from(item as Map))
          .toList();
      setState(() {
        _prescriptions = [..._prescriptions, ...page];
        _hasMore = page.length == 50;
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _loadingMore = false);
    }
  }

  Future<void> _addPrescription() async {
    final medication = TextEditingController();
    final dosage = TextEditingController();
    final route = TextEditingController();
    final frequency = TextEditingController();
    final durationDays = TextEditingController();
    final instructions = TextEditingController();
    final formKey = GlobalKey<FormState>();
    var startDate = DateTime.now();
    DateTime? endDate;
    TimeOfDay? reminderTime;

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
                    TextFormField(
                      controller: durationDays,
                      keyboardType: TextInputType.number,
                      decoration: const InputDecoration(
                        labelText: 'Duration (days, optional)',
                        hintText: 'e.g. 3',
                      ),
                    ),
                    const SizedBox(height: 8),
                    Align(
                      alignment: Alignment.centerLeft,
                      child: Wrap(
                        spacing: 8,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        children: [
                          TextButton.icon(
                            onPressed: () async {
                              final picked = await showTimePicker(
                                context: dialogContext,
                                initialTime:
                                    reminderTime ??
                                    const TimeOfDay(hour: 21, minute: 0),
                              );
                              if (picked != null) {
                                setDialogState(() => reminderTime = picked);
                              }
                            },
                            icon: const Icon(Icons.alarm_outlined),
                            label: Text(
                              reminderTime == null
                                  ? 'Set daily reminder time'
                                  : 'Daily reminder at ${reminderTime!.format(context)}',
                            ),
                          ),
                          if (reminderTime != null)
                            TextButton(
                              onPressed: () =>
                                  setDialogState(() => reminderTime = null),
                              child: const Text('Clear'),
                            ),
                        ],
                      ),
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
                          'Starts ${formatDateLabel(startDate.toIso8601String())}',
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
                                  : 'Ends ${formatDateLabel(endDate!.toIso8601String())}',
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
                final parsedDays = int.tryParse(durationDays.text.trim());
                final reminderStr = reminderTime == null
                    ? null
                    : '${reminderTime!.hour.toString().padLeft(2, '0')}:${reminderTime!.minute.toString().padLeft(2, '0')}';
                Navigator.of(dialogContext).pop({
                  'medication_name': medication.text.trim(),
                  'dosage': dosage.text.trim(),
                  'route': route.text.trim(),
                  'frequency': frequency.text.trim(),
                  'start_date': dateValue(startDate),
                  'end_date': endDate == null ? null : dateValue(endDate!),
                  if (parsedDays != null && parsedDays > 0)
                    'duration_days': parsedDays,
                  'reminder_time': ?reminderStr,
                  if (reminderStr != null) 'reminder_timezone': 'Asia/Kolkata',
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
    durationDays.dispose();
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
        if (_error != null) ErrorBanner(message: _error!, onRetry: _load),
        Expanded(
          child: _loading
              ? const LoadingState(message: 'Loading prescriptions')
              : RefreshIndicator(
                  onRefresh: _load,
                  child: ListView(
                    padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
                    children: [
                      const SectionHeading(
                        title: 'Medication history',
                        subtitle:
                            'Prescriptions recorded for this active connection',
                      ),
                      const SizedBox(height: 10),
                      Text(
                        'Enter the medication plan you have provided to the patient.',
                        style: TextStyle(
                          color: Theme.of(context).colorScheme.onSurfaceVariant,
                          height: 1.4,
                        ),
                      ),
                      const SizedBox(height: 16),
                      FilledButton.icon(
                        onPressed: _saving ? null : _addPrescription,
                        icon: const Icon(Icons.add_rounded),
                        label: ButtonLabel(
                          label: 'Add prescription',
                          busy: _saving,
                        ),
                      ),
                      const SizedBox(height: 16),
                      if (_prescriptions.isEmpty)
                        const EmptyCard(
                          icon: Icons.medication_outlined,
                          title: 'No prescriptions yet',
                          subtitle:
                              'New medication instructions will appear here.',
                        )
                      else
                        ..._prescriptions.map(
                          (prescription) =>
                              PrescriptionCard(prescription: prescription),
                        ),
                      if (_hasMore)
                        Align(
                          alignment: Alignment.center,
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
                              _loadingMore ? 'Loading…' : 'Load older',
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
}

String? _requiredFormValue(String? value) =>
    value == null || value.trim().isEmpty ? 'Enter a value.' : null;
