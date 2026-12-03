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

  Future<void> _saveAsHealthRecord() async {
    if (_extracted == null) return;
    setState(() => _saving = true);

    try {
      final now = DateTime.now();
      final dateStr =
          '${now.year.toString().padLeft(4, '0')}-${now.month.toString().padLeft(2, '0')}-${now.day.toString().padLeft(2, '0')}';

      final symptomsList = (_extracted!['symptoms'] as List? ?? [])
          .map((s) => (s as Map)['name'])
          .join(', ');

      final notesBuffer = StringBuffer();
      notesBuffer.writeln('AI Smart Intake extraction:');
      notesBuffer.writeln('Symptoms: $symptomsList');
      if (_extracted!['duration_overall'] != null) {
        notesBuffer.writeln('Duration: ${_extracted!['duration_overall']}');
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
                          'Describe how you feel in English, Hindi, or Marathi',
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
                  hintText: 'e.g., "I have a severe headache and mild fever since yesterday" or "मुझे कल से सर दर्द है"',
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
                  label: Text(_analyzing ? 'Analyzing Symptoms…' : 'Extract Structured Symptoms'),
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
                const SizedBox(height: 18),
                const Divider(),
                const SizedBox(height: 8),
                Text(
                  'Chief Complaint: ${_extracted!['chief_complaint']}',
                  style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                ),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 6,
                  children: (_extracted!['symptoms'] as List? ?? []).map((s) {
                    final item = s as Map;
                    return Chip(
                      label: Text('${item['name']} (${item['severity']})'),
                      backgroundColor: MedConnectTokens.brand.withValues(alpha: 0.1),
                    );
                  }).toList(),
                ),
                if ((_extracted!['missing_information'] as List? ?? []).isNotEmpty) ...[
                  const SizedBox(height: 10),
                  const Text(
                    'Notes for Doctor:',
                    style: TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
                  ),
                  ...(_extracted!['missing_information'] as List).map(
                    (msg) => Text('• $msg', style: const TextStyle(fontSize: 12, color: Colors.blueGrey)),
                  ),
                ],
                const SizedBox(height: 16),
                SizedBox(
                  width: double.infinity,
                  child: OutlinedButton.icon(
                    onPressed: _saving ? null : _saveAsHealthRecord,
                    icon: _saving
                        ? const SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2))
                        : const Icon(Icons.bookmark_add_outlined),
                    label: Text(_saving ? 'Saving to Records…' : 'Save as Health Record'),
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
