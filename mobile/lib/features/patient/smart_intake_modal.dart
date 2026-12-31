import 'package:flutter/material.dart';
import '../../services/medconnect_api.dart';
import '../../theme/medconnect_design_system.dart';
import '../../widgets/glass_components.dart';

class SmartIntakeModal extends StatefulWidget {
  const SmartIntakeModal({
    required this.api,
    required this.token,
    required this.onRecordSaved,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final VoidCallback onRecordSaved;

  @override
  State<SmartIntakeModal> createState() => _SmartIntakeModalState();
}

class _SmartIntakeModalState extends State<SmartIntakeModal> {
  final _controller = TextEditingController();
  bool _analyzing = false;
  bool _saving = false;
  Map<String, dynamic>? _extracted;
  String? _error;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _analyzeStatement() async {
    final text = _controller.text.trim();
    if (text.length < 3) return;

    setState(() {
      _analyzing = true;
      _error = null;
    });

    try {
      final res = await widget.api.post(
        'ai/smart-intake',
        token: widget.token,
        body: {'statement': text},
      );
      if (mounted) {
        setState(() {
          _extracted = Map<String, dynamic>.from(res as Map);
          _analyzing = false;
        });
      }
    } on ApiException catch (e) {
      if (mounted) {
        setState(() {
          _error = e.message;
          _analyzing = false;
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() {
          _error = 'Unable to analyze symptoms. Please check connection.';
          _analyzing = false;
        });
      }
    }
  }

  Future<void> _appendAndReanalyze(String addition) async {
    final current = _controller.text.trim();
    _controller.text = current.isEmpty ? addition : '$current, $addition';
    _controller.selection = TextSelection.fromPosition(
      TextPosition(offset: _controller.text.length),
    );
    await _analyzeStatement();
  }

  Future<void> _saveAsHealthRecord() async {
    if (_extracted == null) return;
    setState(() => _saving = true);

    try {
      final now = DateTime.now();
      final dateStr =
          '${now.year.toString().padLeft(4, '0')}-${now.month.toString().padLeft(2, '0')}-${now.day.toString().padLeft(2, '0')}';

      final symptoms = (_extracted!['symptoms'] as List? ?? []);
      final negated = (_extracted!['negated_symptoms'] as List? ?? []);
      final allergies = (_extracted!['allergies_mentioned'] as List? ?? []);
      final meds = (_extracted!['current_medications_mentioned'] as List? ?? []);
      final missing = (_extracted!['missing_information'] as List? ?? []);
      final redFlags = (_extracted!['red_flags'] as List? ?? []);

      final notesBuffer = StringBuffer();
      notesBuffer.writeln(
        'AI Smart Intake (${_extracted!['extraction_method'] == 'configured_llm' ? 'AI extraction' : 'local rules'}, lang: ${_extracted!['detected_language'] ?? 'en'}):',
      );
      if (symptoms.isNotEmpty) {
        final formatted = symptoms.map((s) {
          final m = s as Map;
          final part = m['body_part'] != null ? ', ${m['body_part']}' : '';
          final dur = m['duration'] != null ? ', ${m['duration']}' : '';
          return '${m['name']} (${m['severity']}$part$dur)';
        }).join('; ');
        notesBuffer.writeln('Symptoms: $formatted');
      }
      if (negated.isNotEmpty) {
        notesBuffer.writeln('Denied / Not present: ${negated.join(', ')}');
      }
      if (_extracted!['duration_overall'] != null) {
        notesBuffer.writeln('Duration: ${_extracted!['duration_overall']}');
      }
      if (allergies.isNotEmpty) {
        notesBuffer.writeln('Allergies: ${allergies.join(', ')}');
      }
      if (meds.isNotEmpty) {
        notesBuffer.writeln('Current medications: ${meds.join(', ')}');
      }
      if (redFlags.isNotEmpty) {
        notesBuffer.writeln('Urgent flags noted: ${redFlags.join(', ')}');
      }
      if (missing.isNotEmpty) {
        notesBuffer.writeln('Follow-up needed: ${missing.join(' ')}');
      }
      notesBuffer.writeln('Original Statement: "${_controller.text.trim()}"');

      await widget.api.post(
        'medical-records',
        token: widget.token,
        body: {
          'title': _extracted!['chief_complaint'] ?? 'Symptom Intake',
          'category': 'visit_summary',
          'recorded_on': dateStr,
          'notes': notesBuffer.toString(),
        },
      );

      widget.onRecordSaved();
      if (mounted) Navigator.of(context).pop();
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final redFlags = (_extracted?['red_flags'] as List? ?? []);
    final symptoms = (_extracted?['symptoms'] as List? ?? []);
    final negated = (_extracted?['negated_symptoms'] as List? ?? []);
    final allergies = (_extracted?['allergies_mentioned'] as List? ?? []);
    final meds = (_extracted?['current_medications_mentioned'] as List? ?? []);
    final missing = (_extracted?['missing_information'] as List? ?? []);
    final isLlm = _extracted?['extraction_method'] == 'configured_llm';

    final missingDuration = _extracted != null && _extracted!['duration_overall'] == null;
    final missingSeverity = symptoms.any((s) => (s as Map)['severity'] == 'unspecified');
    final missingAllergy = allergies.isEmpty;

    return Dialog(
      backgroundColor: Colors.transparent,
      insetPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 24),
      child: GlassCard(
        blur: true,
        padding: const EdgeInsets.all(20),
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(
                      color: MedConnectTokens.brand.withValues(alpha: 0.15),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: const Icon(
                      Icons.auto_awesome,
                      color: MedConnectTokens.brand,
                      size: 24,
                    ),
                  ),
                  const SizedBox(width: 12),
                  const Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'AI Smart Intake',
                          style: TextStyle(
                            fontSize: 18,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                        Text(
                          'Describe any symptom in English, Hindi, or Marathi',
                          style: TextStyle(
                            fontSize: 12,
                            color: Colors.blueGrey,
                          ),
                        ),
                      ],
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close_rounded),
                    onPressed: () => Navigator.of(context).pop(),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              TextField(
                controller: _controller,
                maxLines: 3,
                style: TextStyle(
                  color: Theme.of(context).colorScheme.onSurface,
                ),
                decoration: InputDecoration(
                  hintText:
                      'e.g., "Blurred vision in left eye for 2 days, no fever" or "मुझे कल से गले में खराश है"',
                  hintStyle: TextStyle(
                    color: Theme.of(context).colorScheme.onSurfaceVariant,
                  ),
                  filled: true,
                  fillColor: Theme.of(context)
                      .colorScheme
                      .surfaceContainerHighest
                      .withValues(alpha: 0.45),
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(14),
                    borderSide: BorderSide(
                      color: Theme.of(context)
                          .colorScheme
                          .outline
                          .withValues(alpha: 0.4),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 12),
              SizedBox(
                width: double.infinity,
                child: FilledButton.icon(
                  onPressed: _analyzing ? null : _analyzeStatement,
                  icon: _analyzing
                      ? const SizedBox.square(
                          dimension: 16,
                          child: CircularProgressIndicator(
                            strokeWidth: 2,
                            color: Colors.white,
                          ),
                        )
                      : const Icon(Icons.psychology_outlined),
                  label: Text(
                    _analyzing ? 'Analyzing Symptoms…' : 'Extract Structured Symptoms',
                  ),
                ),
              ),
              if (_error != null) ...[
                const SizedBox(height: 12),
                Text(
                  _error!,
                  style: const TextStyle(color: Colors.red, fontSize: 13),
                ),
              ],
              if (_extracted != null) ...[
                const SizedBox(height: 16),
                const Divider(),
                const SizedBox(height: 8),
                if (redFlags.isNotEmpty) ...[
                  Container(
                    width: double.infinity,
                    margin: const EdgeInsets.only(bottom: 10),
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: isDark
                          ? const Color(0xFF421919)
                          : const Color(0xFFFEE2E2),
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(
                        color: isDark
                            ? const Color(0xFFEF4444)
                            : const Color(0xFFDC2626),
                      ),
                    ),
                    child: Text(
                      'Urgent warning sign mentioned (${redFlags.join(', ')}). '
                      'If you feel severely unwell, please seek prompt emergency medical care.',
                      style: TextStyle(
                        fontSize: 12.5,
                        fontWeight: FontWeight.w600,
                        color: isDark
                            ? const Color(0xFFFECACA)
                            : const Color(0xFF7F1D1D),
                      ),
                    ),
                  ),
                ],
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        'Chief Complaint: ${_extracted!['chief_complaint']}',
                        style: const TextStyle(
                          fontWeight: FontWeight.bold,
                          fontSize: 15,
                        ),
                      ),
                    ),
                    Chip(
                      visualDensity: VisualDensity.compact,
                      label: Text(
                        isLlm ? 'AI Extraction' : 'Local Rules',
                        style: const TextStyle(fontSize: 11),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                if (symptoms.isNotEmpty)
                  Wrap(
                    spacing: 8,
                    runSpacing: 6,
                    children: symptoms.map((s) {
                      final item = s as Map;
                      final part = item['body_part'] != null
                          ? ' · ${item['body_part']}'
                          : '';
                      return Chip(
                        label: Text(
                          '${item['name']} (${item['severity']}$part)',
                        ),
                        backgroundColor:
                            MedConnectTokens.brand.withValues(alpha: 0.12),
                      );
                    }).toList(),
                  ),
                if (negated.isNotEmpty) ...[
                  const SizedBox(height: 6),
                  Text(
                    'Denied / Not present: ${negated.join(', ')}',
                    style: TextStyle(
                      fontSize: 12,
                      color: Theme.of(context).colorScheme.onSurfaceVariant,
                    ),
                  ),
                ],
                if (allergies.isNotEmpty) ...[
                  const SizedBox(height: 6),
                  Text(
                    'Allergies noted: ${allergies.join(', ')}',
                    style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w500),
                  ),
                ],
                if (meds.isNotEmpty) ...[
                  const SizedBox(height: 4),
                  Text(
                    'Current medicines: ${meds.join(', ')}',
                    style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w500),
                  ),
                ],
                if (missingDuration || missingSeverity || missingAllergy) ...[
                  const SizedBox(height: 12),
                  const Text(
                    'Quick-add missing details:',
                    style: TextStyle(fontWeight: FontWeight.w600, fontSize: 12.5),
                  ),
                  const SizedBox(height: 6),
                  Wrap(
                    spacing: 6,
                    runSpacing: 6,
                    children: [
                      if (missingSeverity) ...[
                        ActionChip(
                          label: const Text('Mild'),
                          onPressed: _analyzing
                              ? null
                              : () => _appendAndReanalyze('mild'),
                        ),
                        ActionChip(
                          label: const Text('Moderate'),
                          onPressed: _analyzing
                              ? null
                              : () => _appendAndReanalyze('moderate'),
                        ),
                        ActionChip(
                          label: const Text('Severe'),
                          onPressed: _analyzing
                              ? null
                              : () => _appendAndReanalyze('severe'),
                        ),
                      ],
                      if (missingDuration) ...[
                        ActionChip(
                          label: const Text('Since today'),
                          onPressed: _analyzing
                              ? null
                              : () => _appendAndReanalyze('since today'),
                        ),
                        ActionChip(
                          label: const Text('For 2 days'),
                          onPressed: _analyzing
                              ? null
                              : () => _appendAndReanalyze('for 2 days'),
                        ),
                      ],
                      if (missingAllergy)
                        ActionChip(
                          label: const Text('No allergies'),
                          onPressed: _analyzing
                              ? null
                              : () => _appendAndReanalyze('no known allergies'),
                        ),
                    ],
                  ),
                ],
                if (missing.isNotEmpty) ...[
                  const SizedBox(height: 10),
                  const Text(
                    'Notes for Doctor:',
                    style: TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
                  ),
                  ...missing.map(
                    (msg) => Text(
                      '• $msg',
                      style: const TextStyle(fontSize: 12, color: Colors.blueGrey),
                    ),
                  ),
                ],
                const SizedBox(height: 16),
                SizedBox(
                  width: double.infinity,
                  child: OutlinedButton.icon(
                    onPressed: _saving ? null : _saveAsHealthRecord,
                    icon: _saving
                        ? const SizedBox.square(
                            dimension: 16,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.bookmark_add_outlined),
                    label: Text(
                      _saving ? 'Saving to Records…' : 'Save as Health Record',
                    ),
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
