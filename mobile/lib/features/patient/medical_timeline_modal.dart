import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';
import '../../theme/medconnect_design_system.dart';
import '../../widgets/glass_components.dart';

class MedicalTimelineModal extends StatefulWidget {
  const MedicalTimelineModal({
    required this.api,
    required this.token,
    required this.patientId,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final String patientId;

  @override
  State<MedicalTimelineModal> createState() => _MedicalTimelineModalState();
}

class _MedicalTimelineModalState extends State<MedicalTimelineModal> {
  bool _loading = true;
  String? _error;
  List<Map<String, dynamic>> _events = [];

  @override
  void initState() {
    super.initState();
    _fetchTimeline();
  }

  Future<void> _fetchTimeline() async {
    setState(() {
      _loading = true;
      _error = null;
    });

    try {
      final res = await widget.api.get(
        'patients/${widget.patientId}/timeline?limit=50',
        token: widget.token,
      );

      if (res is Map<String, dynamic> && res['timeline'] is List) {
        setState(() {
          _events = (res['timeline'] as List)
              .map((e) => Map<String, dynamic>.from(e as Map))
              .toList();
          _loading = false;
        });
      } else {
        setState(() {
          _events = [];
          _loading = false;
        });
      }
    } catch (e) {
      setState(() {
        _error = 'Failed to load medical timeline: $e';
        _loading = false;
      });
    }
  }

  Color _severityColor(String? severity) {
    switch (severity?.toLowerCase()) {
      case 'urgent':
        return Colors.redAccent;
      case 'warning':
        return Colors.orangeAccent;
      case 'info':
        return MedConnectTokens.brand;
      default:
        return Colors.teal;
    }
  }

  IconData _eventIcon(String? type) {
    switch (type) {
      case 'vital':
        return Icons.monitor_heart_outlined;
      case 'summary':
        return Icons.auto_awesome;
      case 'alert':
        return Icons.warning_amber_rounded;
      case 'appointment':
        return Icons.calendar_today_outlined;
      default:
        return Icons.history;
    }
  }

  @override
  Widget build(BuildContext context) {
    return Dialog(
      backgroundColor: Colors.transparent,
      insetPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 24),
      child: GlassCard(
        padding: const EdgeInsets.all(20),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                const Icon(Icons.timeline, color: MedConnectTokens.brand),
                const SizedBox(width: 10),
                const Expanded(
                  child: Text(
                    'Patient Medical Timeline',
                    style: TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.bold,
                      color: MedConnectTokens.brand,
                    ),
                  ),
                ),
                IconButton(
                  icon: const Icon(Icons.refresh),
                  onPressed: _loading ? null : _fetchTimeline,
                ),
                IconButton(
                  icon: const Icon(Icons.close),
                  onPressed: () => Navigator.of(context).pop(),
                ),
              ],
            ),
            const Divider(),
            if (_loading)
              const Padding(
                padding: EdgeInsets.all(32),
                child: Center(child: CircularProgressIndicator()),
              )
            else if (_error != null)
              Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  children: [
                    Text(_error!, style: const TextStyle(color: Colors.redAccent)),
                    const SizedBox(height: 8),
                    ElevatedButton(
                      onPressed: _fetchTimeline,
                      child: const Text('Retry'),
                    ),
                  ],
                ),
              )
            else if (_events.isEmpty)
              const Padding(
                padding: EdgeInsets.all(32),
                child: Center(
                  child: Text(
                    'No timeline events logged yet.\nRecord vitals or schedule appointments to populate.',
                    textAlign: TextAlign.center,
                    style: TextStyle(color: Colors.grey),
                  ),
                ),
              )
            else
              Flexible(
                child: ListView.separated(
                  shrinkWrap: true,
                  itemCount: _events.length,
                  separatorBuilder: (_, _) => const SizedBox(height: 10),
                  itemBuilder: (context, index) {
                    final item = _events[index];
                    final type = item['type'] as String?;
                    final title = item['title'] as String? ?? 'Event';
                    final timestamp = item['timestamp'] as String? ?? '';
                    final severity = item['severity'] as String? ?? 'normal';
                    final value = item['value'] as String?;
                    final rawNotes = item['notes'] as String? ?? item['doctor_notes'] as String?;
                    final notes = rawNotes
                        ?.replaceAll(RegExp(r'\bsmartwatch\s*', caseSensitive: false), '')
                        .trim();

                    return Container(
                      decoration: BoxDecoration(
                        color: Colors.white.withValues(alpha: 0.05),
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(
                          color: _severityColor(severity).withValues(alpha: 0.3),
                        ),
                      ),
                      padding: const EdgeInsets.all(12),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          CircleAvatar(
                            radius: 18,
                            backgroundColor: _severityColor(severity).withValues(alpha: 0.15),
                            child: Icon(
                              _eventIcon(type),
                              size: 18,
                              color: _severityColor(severity),
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    Expanded(
                                      child: Text(
                                        title,
                                        style: const TextStyle(
                                          fontWeight: FontWeight.w600,
                                          fontSize: 14,
                                        ),
                                      ),
                                    ),
                                    if (value != null)
                                      Container(
                                        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                        decoration: BoxDecoration(
                                          color: _severityColor(severity).withValues(alpha: 0.2),
                                          borderRadius: BorderRadius.circular(4),
                                        ),
                                        child: Text(
                                          value,
                                          style: TextStyle(
                                            fontSize: 12,
                                            fontWeight: FontWeight.bold,
                                            color: _severityColor(severity),
                                          ),
                                        ),
                                      ),
                                  ],
                                ),
                                if (notes != null && notes.isNotEmpty) ...[
                                  const SizedBox(height: 4),
                                  Text(
                                    notes,
                                    style: TextStyle(fontSize: 12, color: Colors.grey[700]),
                                  ),
                                ],
                                const SizedBox(height: 4),
                                Text(
                                  timestamp.length >= 16 ? timestamp.substring(0, 16).replaceFirst('T', ' ') : timestamp,
                                  style: TextStyle(fontSize: 10, color: Colors.grey[500]),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                    );
                  },
                ),
              ),
          ],
        ),
      ),
    );
  }
}
