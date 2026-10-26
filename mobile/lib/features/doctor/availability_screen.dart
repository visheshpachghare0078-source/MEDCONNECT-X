import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';
import 'availability_time_range.dart';

class DoctorAvailabilityScreen extends StatefulWidget {
  const DoctorAvailabilityScreen({
    required this.api,
    required this.token,
    super.key,
  });
  final MedConnectApi api;
  final String token;

  @override
  State<DoctorAvailabilityScreen> createState() =>
      _DoctorAvailabilityScreenState();
}

class _DoctorAvailabilityScreenState extends State<DoctorAvailabilityScreen> {
  static const _days = [
    'Monday',
    'Tuesday',
    'Wednesday',
    'Thursday',
    'Friday',
    'Saturday',
    'Sunday',
  ];
  final List<Map<String, dynamic>> _blocks = [];
  bool _loading = true;
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    if (mounted) {
      setState(() {
        _loading = true;
        _error = null;
      });
    }
    try {
      final data = await widget.api.get(
        'doctor/availability',
        token: widget.token,
      );
      if (!mounted) return;
      setState(() {
        _error = null;
        _blocks
          ..clear()
          ..addAll(
            (data as List).map((row) => Map<String, dynamic>.from(row as Map)),
          );
      });
    } on ApiException catch (error) {
      if (mounted) {
        setState(() => _error = error.message);
      }
    } catch (_) {
      if (mounted) {
        setState(
          () => _error = 'Unable to load availability. Please try again.',
        );
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _addBlock() async {
    var weekday = 0;
    var start = const TimeOfDay(hour: 9, minute: 0);
    var end = const TimeOfDay(hour: 17, minute: 0);
    String? validationError;
    final result = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, refresh) => AlertDialog(
          title: const Text('Add weekly availability'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              DropdownButtonFormField<int>(
                initialValue: weekday,
                decoration: const InputDecoration(labelText: 'Day'),
                items: List.generate(
                  7,
                  (i) => DropdownMenuItem(value: i, child: Text(_days[i])),
                ),
                onChanged: (value) => refresh(() => weekday = value ?? 0),
              ),
              TextButton(
                onPressed: () async {
                  final value = await showTimePicker(
                    context: context,
                    initialTime: start,
                  );
                  if (value != null) {
                    refresh(() {
                      start = value;
                      validationError = null;
                    });
                  }
                },
                child: Text('Starts ${start.format(context)}'),
              ),
              TextButton(
                onPressed: () async {
                  final value = await showTimePicker(
                    context: context,
                    initialTime: end,
                  );
                  if (value != null) {
                    refresh(() {
                      end = value;
                      validationError = null;
                    });
                  }
                },
                child: Text('Ends ${end.format(context)}'),
              ),
              const Text(
                'Times use Asia/Kolkata. Change the timezone in code if your practice is elsewhere.',
                style: TextStyle(fontSize: 12),
              ),
              if (validationError != null) ...[
                const SizedBox(height: 8),
                Text(
                  validationError!,
                  style: TextStyle(color: Theme.of(context).colorScheme.error),
                ),
              ],
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () {
                if (!isValidAvailabilityTimeRange(start, end)) {
                  refresh(
                    () =>
                        validationError = 'End time must be after start time.',
                  );
                  return;
                }
                Navigator.pop(context, {
                  'weekday': weekday,
                  'starts_at':
                      '${start.hour.toString().padLeft(2, '0')}:${start.minute.toString().padLeft(2, '0')}',
                  'ends_at':
                      '${end.hour.toString().padLeft(2, '0')}:${end.minute.toString().padLeft(2, '0')}',
                  'timezone': 'Asia/Kolkata',
                });
              },
              child: const Text('Add'),
            ),
          ],
        ),
      ),
    );
    if (result != null) setState(() => _blocks.add(result));
  }

  Future<void> _save() async {
    setState(() => _saving = true);
    try {
      final data = await widget.api.put(
        'doctor/availability',
        token: widget.token,
        body: {'blocks': _blocks},
      );
      if (!mounted) return;
      setState(() {
        _blocks
          ..clear()
          ..addAll(
            (data as List).map((row) => Map<String, dynamic>.from(row as Map)),
          );
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Weekly availability saved.')),
      );
    } on ApiException catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(error.message)));
      }
    } catch (_) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Unable to save availability. Please try again.'),
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Appointment availability')),
    body: _loading
        ? const Center(child: CircularProgressIndicator())
        : _error != null
        ? ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Card(
                child: ListTile(
                  leading: const Icon(Icons.error_outline),
                  title: const Text('Availability could not be loaded'),
                  subtitle: Text(_error!),
                ),
              ),
              FilledButton.icon(
                onPressed: _load,
                icon: const Icon(Icons.refresh),
                label: const Text('Retry'),
              ),
            ],
          )
        : ListView(
            padding: const EdgeInsets.all(16),
            children: [
              const Text(
                'Set repeating weekly hours. Patients with an active care connection can request open times. Appointment requests still need your confirmation.',
              ),
              const SizedBox(height: 12),
              if (_blocks.isEmpty)
                const Card(
                  child: ListTile(
                    title: Text('No weekly hours set'),
                    subtitle: Text(
                      'Add times when patients may request visits.',
                    ),
                  ),
                ),
              ..._blocks.asMap().entries.map((entry) {
                final i = entry.key;
                final block = entry.value;
                return Card(
                  child: ListTile(
                    title: Text(_days[block['weekday'] as int]),
                    subtitle: Text(
                      '${block['starts_at']}–${block['ends_at']} · ${block['timezone']}',
                    ),
                    trailing: IconButton(
                      tooltip: 'Remove hours',
                      icon: const Icon(Icons.delete_outline),
                      onPressed: () => setState(() => _blocks.removeAt(i)),
                    ),
                  ),
                );
              }),
              OutlinedButton.icon(
                onPressed: _addBlock,
                icon: const Icon(Icons.add),
                label: const Text('Add weekly hours'),
              ),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: _saving ? null : _save,
                child: Text(_saving ? 'Saving…' : 'Save availability'),
              ),
            ],
          ),
  );
}
