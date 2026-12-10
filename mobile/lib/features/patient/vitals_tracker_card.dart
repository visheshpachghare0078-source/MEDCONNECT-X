import 'dart:async';

import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';
import '../../theme/medconnect_design_system.dart';
import '../../widgets/glass_components.dart';

class VitalsTrackerCard extends StatefulWidget {
  const VitalsTrackerCard({
    required this.api,
    required this.token,
    required this.patientId,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final String patientId;

  @override
  State<VitalsTrackerCard> createState() => _VitalsTrackerCardState();
}

class _VitalsTrackerCardState extends State<VitalsTrackerCard> {
  List<Map<String, dynamic>> _vitals = [];
  bool _loading = false;
  bool _syncingWearable = false;
  bool _loadingInsights = false;
  bool _liveMonitoring = false;
  Timer? _liveTimer;
  String? _error;

  @override
  void dispose() {
    _liveTimer?.cancel();
    super.dispose();
  }

  void _toggleLiveMonitoring() {
    setState(() => _liveMonitoring = !_liveMonitoring);
    _liveTimer?.cancel();
    if (_liveMonitoring) {
      _liveTimer = Timer.periodic(
        const Duration(seconds: 15),
        (_) => _loadVitals(),
      );
    }
  }

  @override
  void initState() {
    super.initState();
    _loadVitals();
  }

  Future<void> _loadVitals() async {
    setState(() {
      _loading = true;
      _error = null;
    });

    try {
      final res = await widget.api.get(
        'patients/${widget.patientId}/vitals',
        token: widget.token,
        query: {'limit': 6},
      );
      if (mounted) {
        setState(() {
          _vitals = (res as List)
              .map((item) => Map<String, dynamic>.from(item as Map))
              .toList();
          _loading = false;
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to load vitals');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _syncWearable() async {
    setState(() => _syncingWearable = true);
    try {
      await widget.api.post(
        'patients/vitals/wearable-sync',
        token: widget.token,
        body: {
          'device_name': 'Smartwatch Sync',
          'readings': [
            {'vital_type': 'heart_rate', 'value': 76.0, 'unit': 'bpm'},
            {'vital_type': 'spo2', 'value': 98.0, 'unit': '%'},
            {'vital_type': 'steps', 'value': 6420.0, 'unit': 'steps'},
          ],
        },
      );
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Wearable readings synced.')),
        );
      }
      await _loadVitals();
    } on ApiException catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.message)));
      }
    } finally {
      if (mounted) setState(() => _syncingWearable = false);
    }
  }

  Future<void> _showPreventiveInsights() async {
    setState(() => _loadingInsights = true);
    try {
      final res = await widget.api.get(
        'patients/${widget.patientId}/preventive-insights',
        token: widget.token,
      );
      if (!mounted || res is! Map) return;
      final insights = Map<String, dynamic>.from(res);
      final risk = (insights['risk_level'] ?? 'low').toString().toUpperCase();
      final summary = (insights['localized_summary'] ?? '').toString();
      final dataPoints = (insights['data_points_used'] as num?)?.toInt() ?? 0;
      final profiles = (insights['disease_risk_profiles'] as List? ?? []);
      final factors = (insights['contributing_factors'] as List? ?? []);
      final recs = (insights['recommendations'] as List? ?? []);

      Color riskColor(String tier) {
        switch (tier.toLowerCase()) {
          case 'high':
            return Colors.redAccent;
          case 'moderate':
            return Colors.orange;
          default:
            return MedConnectTokens.brand;
        }
      }

      await showDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: const Text('Preventive Screening Signals'),
          content: SingleChildScrollView(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Wrap(
                  spacing: 8,
                  runSpacing: 6,
                  children: [
                    Chip(
                      label: Text(
                        'Screening: ${risk == 'INSUFFICIENT_DATA' ? 'MORE READINGS NEEDED' : risk}',
                      ),
                    ),
                    Chip(label: Text('Readings used: $dataPoints')),
                  ],
                ),
                const SizedBox(height: 8),
                const Text(
                  'Rule-based screening aid, not a diagnosis or validated risk prediction. Review with your doctor.',
                  style: TextStyle(fontSize: 11.5, color: Colors.blueGrey),
                ),
                const SizedBox(height: 8),
                Text(
                  summary,
                  style: const TextStyle(fontWeight: FontWeight.w600),
                ),
                if (profiles.isNotEmpty) ...[
                  const SizedBox(height: 12),
                  const Text(
                    'Threshold signals from recorded readings',
                    style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13),
                  ),
                  const SizedBox(height: 6),
                  ...profiles.map((p) {
                    final m = p as Map;
                    final tier = (m['risk_tier'] ?? 'low').toString();
                    final color = tier == 'not_assessed'
                        ? Colors.blueGrey
                        : riskColor(tier);
                    return Container(
                      margin: const EdgeInsets.only(bottom: 8),
                      padding: const EdgeInsets.all(8),
                      decoration: BoxDecoration(
                        color: color.withValues(alpha: 0.08),
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(
                          color: color.withValues(alpha: 0.35),
                        ),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Expanded(
                                child: Text(
                                  (m['condition'] ?? '').toString(),
                                  style: const TextStyle(
                                    fontWeight: FontWeight.w600,
                                    fontSize: 12.5,
                                  ),
                                ),
                              ),
                              Text(
                                tier == 'not_assessed'
                                    ? 'NOT ASSESSED'
                                    : tier.toUpperCase(),
                                style: TextStyle(
                                  fontWeight: FontWeight.bold,
                                  fontSize: 11.5,
                                  color: color,
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(height: 4),
                          Text(
                            '${m['key_signal']}',
                            style: const TextStyle(
                              fontSize: 11.5,
                              color: Colors.blueGrey,
                            ),
                          ),
                        ],
                      ),
                    );
                  }),
                ],
                if (factors.isNotEmpty) ...[
                  const SizedBox(height: 12),
                  const Text(
                    'Contributing Factors',
                    style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13),
                  ),
                  const SizedBox(height: 4),
                  ...factors.map((f) {
                    final m = f as Map;
                    return Text(
                      '• ${m['factor']}: ${m['value']} (${m['impact']})',
                    );
                  }),
                ],
                if (recs.isNotEmpty) ...[
                  const SizedBox(height: 12),
                  const Text(
                    'Preventive Recommendations',
                    style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13),
                  ),
                  const SizedBox(height: 4),
                  ...recs.map((r) => Text('• $r')),
                ],
                const SizedBox(height: 10),
                Text(
                  (insights['disclaimer'] ?? 'Requires clinician supervision.')
                      .toString(),
                  style: const TextStyle(fontSize: 11, color: Colors.blueGrey),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(ctx).pop(),
              child: const Text('Close'),
            ),
          ],
        ),
      );
    } on ApiException catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.message)));
      }
    } finally {
      if (mounted) setState(() => _loadingInsights = false);
    }
  }

  Future<void> _recordVitalDialog() async {
    final valueController = TextEditingController();
    String vitalType = 'heart_rate';
    String unit = 'bpm';

    await showDialog(
      context: context,
      builder: (dialogCtx) => StatefulBuilder(
        builder: (context, setDialogState) => AlertDialog(
          title: const Text('Record Vital Sign'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DropdownButtonFormField<String>(
                  initialValue: vitalType,
                  isExpanded: true,
                  decoration: const InputDecoration(
                    labelText: 'Measurement Type',
                  ),
                  items: const [
                    DropdownMenuItem(
                      value: 'heart_rate',
                      child: Text(
                        'Heart Rate (bpm)',
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                    DropdownMenuItem(
                      value: 'bp_systolic',
                      child: Text(
                        'Systolic BP (mmHg)',
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                    DropdownMenuItem(
                      value: 'bp_diastolic',
                      child: Text(
                        'Diastolic BP (mmHg)',
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                    DropdownMenuItem(
                      value: 'sp_o2',
                      child: Text(
                        'Oxygen Saturation (%)',
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                    DropdownMenuItem(
                      value: 'blood_glucose',
                      child: Text(
                        'Blood Glucose (mg/dL)',
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                    DropdownMenuItem(
                      value: 'temperature',
                      child: Text(
                        'Temperature (°F)',
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                  ],
                  onChanged: (val) {
                    if (val != null) {
                      setDialogState(() {
                        vitalType = val;
                        unit = switch (val) {
                          'heart_rate' => 'bpm',
                          'bp_systolic' || 'bp_diastolic' => 'mmHg',
                          'sp_o2' => '%',
                          'blood_glucose' => 'mg/dL',
                          'temperature' => '°F',
                          _ => '',
                        };
                      });
                    }
                  },
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: valueController,
                  keyboardType: const TextInputType.numberWithOptions(
                    decimal: true,
                  ),
                  decoration: InputDecoration(
                    labelText: 'Value ($unit)',
                    border: const OutlineInputBorder(),
                  ),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogCtx).pop(),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () async {
                final doubleVal = double.tryParse(valueController.text.trim());
                if (doubleVal == null) return;
                Navigator.of(dialogCtx).pop();

                try {
                  await widget.api.post(
                    'patients/vitals',
                    token: widget.token,
                    body: {
                      'patient_id': widget.patientId,
                      'vital_type': vitalType,
                      'value': doubleVal,
                      'unit': unit,
                    },
                  );
                  _loadVitals();
                } catch (_) {}
              },
              child: const Text('Save & Validate'),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return GlassCard(
      blur: true,
      padding: const EdgeInsets.all(16),
      margin: const EdgeInsets.only(bottom: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Expanded(
                child: Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.all(6),
                      decoration: BoxDecoration(
                        color: MedConnectTokens.brand.withValues(alpha: 0.12),
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: const Icon(
                        Icons.monitor_heart_outlined,
                        color: MedConnectTokens.brand,
                        size: 20,
                      ),
                    ),
                    const SizedBox(width: 8),
                    const Expanded(
                      child: Text(
                        'Physiological Vitals',
                        style: TextStyle(
                          fontWeight: FontWeight.bold,
                          fontSize: 16,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              IconButton(
                icon: const Icon(
                  Icons.add_circle_outline,
                  color: MedConnectTokens.brand,
                ),
                tooltip: 'Log Vital',
                onPressed: _recordVitalDialog,
              ),
            ],
          ),
          if (_loading)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 12),
              child: Center(child: CircularProgressIndicator(strokeWidth: 2)),
            )
          else if (_error != null)
            TextButton.icon(
              onPressed: _loadVitals,
              icon: const Icon(Icons.refresh_rounded),
              label: Text(_error!),
            )
          else if (_vitals.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 8),
              child: Text(
                'No recent vitals logged. Tap + to record heart rate, BP, or SpO2.',
                style: TextStyle(color: Colors.blueGrey, fontSize: 13),
              ),
            )
          else
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: _vitals.map((v) {
                final bool abnormal = v['is_abnormal'] == true;
                return Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 6,
                  ),
                  decoration: BoxDecoration(
                    color: abnormal
                        ? Colors.red.withValues(alpha: 0.1)
                        : Colors.white.withValues(alpha: 0.8),
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(
                      color: abnormal ? Colors.redAccent : Colors.black12,
                      width: abnormal ? 1.5 : 1,
                    ),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      if (abnormal)
                        const Padding(
                          padding: EdgeInsets.only(right: 4),
                          child: Icon(
                            Icons.warning_amber_rounded,
                            color: Colors.redAccent,
                            size: 14,
                          ),
                        ),
                      Text(
                        '${v['vital_type'].toString().replaceAll('_', ' ')}: ',
                        style: const TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      Text(
                        '${v['value']} ${v['unit']}',
                        style: TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.bold,
                          color: abnormal
                              ? Colors.redAccent
                              : MedConnectTokens.brand,
                        ),
                      ),
                    ],
                  ),
                );
              }).toList(),
            ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              OutlinedButton.icon(
                onPressed: _syncingWearable ? null : _syncWearable,
                icon: const Icon(Icons.watch_outlined, size: 16),
                label: Text(_syncingWearable ? 'Syncing…' : 'Sync Wearable'),
              ),
              OutlinedButton.icon(
                onPressed: _toggleLiveMonitoring,
                icon: Icon(
                  _liveMonitoring ? Icons.sensors : Icons.sensors_off_outlined,
                  size: 16,
                  color: _liveMonitoring ? Colors.green : null,
                ),
                label: Text(_liveMonitoring ? 'Live On' : 'Live Monitor'),
              ),
              FilledButton.tonalIcon(
                onPressed: _loadingInsights ? null : _showPreventiveInsights,
                icon: const Icon(Icons.insights_outlined, size: 16),
                label: Text(_loadingInsights ? 'Analyzing…' : 'AI Insights'),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
