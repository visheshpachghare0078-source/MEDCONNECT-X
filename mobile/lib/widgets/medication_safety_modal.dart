import 'package:flutter/material.dart';

import '../services/medconnect_api.dart';
import '../theme/medconnect_design_system.dart';
import 'glass_components.dart';

class MedicationSafetyModal extends StatefulWidget {
  const MedicationSafetyModal({
    required this.api,
    required this.token,
    super.key,
  });

  final MedConnectApi api;
  final String token;

  @override
  State<MedicationSafetyModal> createState() => _MedicationSafetyModalState();
}

class _MedicationSafetyModalState extends State<MedicationSafetyModal> {
  final _medicationsController = TextEditingController();
  final _allergiesController = TextEditingController();

  bool _checking = false;
  String? _error;
  Map<String, dynamic>? _result;

  @override
  void dispose() {
    _medicationsController.dispose();
    _allergiesController.dispose();
    super.dispose();
  }

  Future<void> _runCheck() async {
    final meds = _medicationsController.text
        .split(',')
        .map((e) => e.trim())
        .where((e) => e.isNotEmpty)
        .toList();
    if (meds.isEmpty) {
      setState(() => _error = 'Enter at least one medication to check.');
      return;
    }

    final allergies = _allergiesController.text
        .split(',')
        .map((e) => e.trim())
        .where((e) => e.isNotEmpty)
        .toList();

    setState(() {
      _checking = true;
      _error = null;
      _result = null;
    });

    try {
      final response = await widget.api.post(
        'safety/check-medications',
        token: widget.token,
        body: {
          'medications': meds,
          'patient_allergies': allergies,
        },
      ) as Map<String, dynamic>;

      if (mounted) {
        setState(() {
          _result = response;
          _checking = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString();
          _checking = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final interactions =
        (_result?['drug_interactions'] as List?)?.cast<Map<String, dynamic>>() ??
            const [];
    final allergyConflicts =
        (_result?['allergy_conflicts'] as List?)?.cast<Map<String, dynamic>>() ??
            const [];
    final isSafe = _result?['is_safe'] as bool?;
    final isHybrid = _result?['check_method'] == 'hybrid_llm';
    final disclaimer = _result?['disclaimer'] as String?;

    final safeBg = isDark ? const Color(0xFF0F2F28) : const Color(0xFFE6F7F2);
    final safeBorder = isDark ? const Color(0xFF2DD4BF) : const Color(0xFF0F766E);
    final safeFg = isDark ? const Color(0xFF99F6E4) : const Color(0xFF115E59);

    final warnBg = isDark ? const Color(0xFF421919) : const Color(0xFFFEE2E2);
    final warnBorder = isDark ? const Color(0xFFF87171) : const Color(0xFFDC2626);
    final warnFg = isDark ? const Color(0xFFFECACA) : const Color(0xFF7F1D1D);

    return Dialog(
      backgroundColor: Colors.transparent,
      insetPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 24),
      child: GlassCard(
        padding: const EdgeInsets.all(20),
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  const Icon(
                    Icons.medication_liquid_outlined,
                    color: MedConnectTokens.brand,
                  ),
                  const SizedBox(width: 8),
                  const Expanded(
                    child: Text(
                      'Medication Safety Check',
                      style: TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close),
                    onPressed: () => Navigator.of(context).pop(),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              Text(
                'Check drug-drug interactions and allergy cross-reactivities (including brand names) before prescribing or taking medications.',
                style: TextStyle(
                  fontSize: 12.5,
                  color: Theme.of(context).colorScheme.onSurfaceVariant,
                ),
              ),
              const SizedBox(height: 14),
              TextField(
                controller: _medicationsController,
                decoration: const InputDecoration(
                  labelText: 'Medications (comma-separated)',
                  hintText: 'e.g. Warfarin, Ecosprin, Amoxicillin',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: _allergiesController,
                decoration: const InputDecoration(
                  labelText: 'Known Allergies (optional, comma-separated)',
                  hintText: 'e.g. Penicillin, Sulfa',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 14),
              FilledButton.icon(
                onPressed: _checking ? null : _runCheck,
                icon: _checking
                    ? const SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: Colors.white,
                        ),
                      )
                    : const Icon(Icons.shield_outlined),
                label: Text(_checking ? 'Checking…' : 'Run Safety Check'),
              ),
              if (_error != null) ...[
                const SizedBox(height: 12),
                Text(
                  _error!,
                  style: const TextStyle(color: Colors.redAccent, fontSize: 12.5),
                ),
              ],
              if (_result != null) ...[
                const SizedBox(height: 16),
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: (isSafe ?? false) ? safeBg : warnBg,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(
                      color: (isSafe ?? false) ? safeBorder : warnBorder,
                    ),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              (isSafe ?? false)
                                  ? 'No known interactions or allergy conflicts detected.'
                                  : 'Safety warning: review flagged conflicts below.',
                              style: TextStyle(
                                fontWeight: FontWeight.w700,
                                color: (isSafe ?? false) ? safeFg : warnFg,
                              ),
                            ),
                          ),
                          const SizedBox(width: 6),
                          Chip(
                            visualDensity: VisualDensity.compact,
                            label: Text(
                              isHybrid ? 'AI + Rules' : 'Local Rules',
                              style: const TextStyle(fontSize: 11),
                            ),
                          ),
                        ],
                      ),
                      for (final item in interactions) ...[
                        const SizedBox(height: 8),
                        Text(
                          '• ${item['title'] ?? 'Drug Interaction'} (${item['severity'] ?? 'warning'})'
                          '${item['involved_drugs'] is List ? ': ${(item['involved_drugs'] as List).join(' + ')}' : ''}\n'
                          '  ${item['description'] ?? ''}',
                          style: TextStyle(fontSize: 12.5, color: warnFg),
                        ),
                      ],
                      for (final item in allergyConflicts) ...[
                        const SizedBox(height: 8),
                        Text(
                          '• ${item['title'] ?? 'Allergy Conflict'} (${item['severity'] ?? 'urgent'})'
                          '${item['medication'] != null ? ': ${item['medication']} vs ${item['allergy'] ?? ''}' : ''}\n'
                          '  ${item['description'] ?? ''}',
                          style: TextStyle(fontSize: 12.5, color: warnFg),
                        ),
                      ],
                      if (disclaimer != null && disclaimer.isNotEmpty) ...[
                        const SizedBox(height: 10),
                        Text(
                          disclaimer,
                          style: TextStyle(
                            fontSize: 11,
                            color: Theme.of(context).colorScheme.onSurfaceVariant,
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
