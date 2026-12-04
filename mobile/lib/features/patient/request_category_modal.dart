import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';
import '../../theme/medconnect_design_system.dart';
import '../../widgets/glass_components.dart';

class RequestCategoryModal extends StatefulWidget {
  const RequestCategoryModal({
    required this.api,
    required this.token,
    super.key,
  });

  final MedConnectApi api;
  final String token;

  @override
  State<RequestCategoryModal> createState() => _RequestCategoryModalState();
}

class _RequestCategoryModalState extends State<RequestCategoryModal> {
  final _controller = TextEditingController();
  bool _loading = false;
  bool _submitting = false;
  String? _error;
  Map<String, dynamic>? _result;
  String? _manualCategory;

  static const _labels = <String, String>{
    'appointment_change': 'Appointment help',
    'records_documents': 'Records or document help',
    'account_connection': 'Account or doctor-connection help',
    'prescription_records': 'Existing prescription-record help',
  };

  static const _tabs = <String, int>{
    'appointment_change': 3,
    'records_documents': 4,
    'account_connection': 1,
    'prescription_records': 4,
  };

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _classify() async {
    final text = _controller.text.trim();
    if (text.length < 4) return;
    setState(() {
      _loading = true;
      _error = null;
      _result = null;
      _manualCategory = null;
    });
    try {
      final response = await widget.api.post(
        'ai/request-category',
        token: widget.token,
        body: {'text': text},
      ) as Map;
      if (mounted) {
        setState(() => _result = Map<String, dynamic>.from(response));
      }
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) {
        setState(
          () => _error = 'Could not get a category suggestion. Check your connection and try again.',
        );
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _continueToSection() async {
    final suggested = _result?['category'] as String?;
    final category = _manualCategory ?? suggested;
    final tab = _tabs[category];
    if (tab == null || _submitting) return;
    setState(() { _submitting = true; _error = null; });
    try {
      await widget.api.post(
        'coordination-requests',
        token: widget.token,
        body: {
          'category': category,
          'suggestion_token': _result?['suggestion_token'],
        },
      );
      if (mounted) Navigator.of(context).pop(tab);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Could not submit this request. Check your connection and try again.');
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final suggested = _result?['category'] as String?;
    final needsChoice = _result?['needs_human_selection'] == true;
    final selectedCategory =
        _manualCategory ?? (needsChoice ? null : suggested);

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
              const Text(
                'Help sort a request',
                style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: 6),
              Text(
                'For one non-clinical request at a time, such as appointments, records, or account access.',
                style: TextStyle(
                  color: Theme.of(context).colorScheme.onSurfaceVariant,
                ),
              ),
              const SizedBox(height: 14),
              TextField(
                controller: _controller,
                minLines: 2,
                maxLines: 4,
                maxLength: 600,
                decoration: const InputDecoration(
                  labelText: 'What do you need help with?',
                  hintText: 'Example: I need to move my appointment next week.',
                  alignLabelWithHint: true,
                ),
              ),
              const SizedBox(height: 8),
              FilledButton.icon(
                onPressed: _loading ? null : _classify,
                icon: _loading
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.auto_awesome),
                label: Text(
                  _loading ? 'Checking request…' : 'Suggest a section',
                ),
              ),
              if (_error != null) ...[
                const SizedBox(height: 10),
                Text(
                  _error!,
                  style: TextStyle(color: Theme.of(context).colorScheme.error),
                ),
              ],
              if (_result != null) ...[
                const SizedBox(height: 14),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: MedConnectTokens.brand.withValues(alpha: 0.10),
                    borderRadius: BorderRadius.circular(14),
                  ),
                  child: Text(
                    _manualCategory != null
                        ? 'You selected: ${_labels[_manualCategory]}'
                        : needsChoice
                        ? 'The model is unsure. Please choose a section yourself.'
                        : 'Suggested section: ${_labels[suggested] ?? 'Other support'}',
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
                const SizedBox(height: 10),
                Wrap(
                  spacing: 8,
                  runSpacing: 4,
                  children: _labels.entries
                      .map(
                        (entry) => ChoiceChip(
                          label: Text(entry.value),
                          selected: selectedCategory == entry.key,
                          onSelected: (selected) => setState(
                            () => _manualCategory = selected ? entry.key : null,
                          ),
                        ),
                      )
                      .toList(),
                ),
                const SizedBox(height: 10),
                const Text(
                  'Demo model trained on synthetic examples. Check the suggestion before continuing. Your description is used only to suggest a section and is not stored. If you submit, your chosen category and the AI suggestion (if any) are saved with this request so we can count corrections. Do not enter symptoms or private details.',
                  style: TextStyle(fontSize: 12, color: Colors.blueGrey),
                ),
                const SizedBox(height: 10),
                FilledButton(
                  onPressed: selectedCategory == null || _submitting
                      ? null
                      : _continueToSection,
                  child: Text(_submitting ? 'Submitting…' : 'Submit category and open section'),
                ),
              ],
              Align(
                alignment: Alignment.centerRight,
                child: TextButton(
                  onPressed: () => Navigator.of(context).maybePop(),
                  child: const Text('Close'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
