import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';
import '../../theme/medconnect_design_system.dart';
import '../../widgets/glass_components.dart';

class LabReportOcrModal extends StatefulWidget {
  const LabReportOcrModal({
    required this.api,
    required this.token,
    this.onRecordSaved,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final VoidCallback? onRecordSaved;

  @override
  State<LabReportOcrModal> createState() => _LabReportOcrModalState();
}

class _LabReportOcrModalState extends State<LabReportOcrModal> {
  bool _scanning = false;
  bool _saving = false;
  String? _error;
  String? _selectedFileName;
  List<Map<String, dynamic>> _detectedMetrics = [];
  String? _textSnippet;

  Future<void> _pickAndAnalyzeImage() async {
    setState(() {
      _error = null;
    });

    final picked = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['png', 'jpg', 'jpeg', 'webp'],
      withData: true,
    );

    if (picked == null || picked.files.isEmpty) return;
    final file = picked.files.first;
    final bytes = file.bytes;
    if (bytes == null) {
      setState(() => _error = 'Could not read file data.');
      return;
    }

    final ext = file.extension?.toLowerCase() ?? 'png';
    final mime = ext == 'png' ? 'image/png' : 'image/jpeg';

    setState(() {
      _scanning = true;
      _selectedFileName = file.name;
    });

    try {
      final res = await widget.api.postMultipart(
        path: 'ocr/analyze-lab-report',
        token: widget.token,
        bytes: bytes,
        filename: file.name,
        contentType: mime,
      );

      if (res is Map<String, dynamic>) {
        setState(() {
          _textSnippet = res['extracted_text_snippet'] as String?;
          final metrics = res['detected_lab_metrics'];
          if (metrics is List) {
            _detectedMetrics = metrics
                .map((m) => Map<String, dynamic>.from(m as Map))
                .toList();
          } else {
            _detectedMetrics = [];
          }
          _scanning = false;
        });
      }
    } catch (e) {
      setState(() {
        _error = 'OCR Analysis failed: $e';
        _scanning = false;
      });
    }
  }

  Future<void> _saveAsMedicalRecord() async {
    if (_detectedMetrics.isEmpty) return;
    setState(() => _saving = true);

    try {
      final metricsDescription = _detectedMetrics.map((m) {
        return '- ${m['test_name']}: ${m['measured_value']} ${m['unit']} (Ref: ${m['reference_range'] ?? 'N/A'})';
      }).join('\n');

      final notes = 'AI-Extracted Lab Metrics from $_selectedFileName:\n\n$metricsDescription\n\n'
          'Status: Requires Clinician Verification.\n\nRaw Text Snippet:\n$_textSnippet';

      await widget.api.post(
        'medical-records',
        token: widget.token,
        body: {
          'title': 'Lab Report - ${_selectedFileName ?? 'Blood Test'}',
          'category': 'lab_result',
          'notes': notes,
        },
      );

      if (!mounted) return;
      widget.onRecordSaved?.call();
      Navigator.of(context).pop();
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Lab report analysis saved to medical records.'),
          backgroundColor: Colors.teal,
        ),
      );
    } catch (e) {
      setState(() {
        _error = 'Failed to save record: $e';
        _saving = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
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
                  const Icon(Icons.document_scanner_outlined, color: MedConnectTokens.brand),
                  const SizedBox(width: 10),
                  const Expanded(
                    child: Text(
                      'AI Lab Report OCR Scanner',
                      style: TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.bold,
                        color: MedConnectTokens.brand,
                      ),
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close),
                    onPressed: () => Navigator.of(context).pop(),
                  ),
                ],
              ),
              const Divider(),
              const SizedBox(height: 10),
              const Text(
                'Upload an image of a laboratory report (blood test, pathology, biochemistry). Computer Vision & OCR will extract structured clinical values.',
                style: TextStyle(fontSize: 13, color: Colors.grey),
              ),
              const SizedBox(height: 16),
              OutlinedButton.icon(
                onPressed: _scanning ? null : _pickAndAnalyzeImage,
                icon: const Icon(Icons.upload_file),
                label: Text(_selectedFileName != null ? 'Change: $_selectedFileName' : 'Select Report Image (PNG/JPG)'),
              ),
              if (_scanning) ...[
                const SizedBox(height: 24),
                const Center(
                  child: Column(
                    children: [
                      CircularProgressIndicator(),
                      SizedBox(height: 12),
                      Text('Running OCR & parsing lab values...', style: TextStyle(fontSize: 13)),
                    ],
                  ),
                ),
              ],
              if (_error != null) ...[
                const SizedBox(height: 16),
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.red.withValues(alpha: 0.1),
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(color: Colors.redAccent.withValues(alpha: 0.3)),
                  ),
                  child: Text(_error!, style: const TextStyle(color: Colors.redAccent, fontSize: 13)),
                ),
              ],
              if (_detectedMetrics.isNotEmpty) ...[
                const SizedBox(height: 20),
                Row(
                  children: [
                    const Icon(Icons.check_circle_outline, color: Colors.teal, size: 20),
                    const SizedBox(width: 8),
                    Text(
                      'Detected Metrics (${_detectedMetrics.length})',
                      style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                ..._detectedMetrics.map((m) {
                  return Container(
                    margin: const EdgeInsets.only(bottom: 8),
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: Colors.white.withValues(alpha: 0.05),
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(color: MedConnectTokens.brand.withValues(alpha: 0.2)),
                    ),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                m['test_name'] as String? ?? 'Test',
                                style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
                              ),
                              if (m['reference_range'] != null)
                                Text(
                                  'Ref: ${m['reference_range']}',
                                  style: TextStyle(fontSize: 11, color: Colors.grey[600]),
                                ),
                            ],
                          ),
                        ),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                          decoration: BoxDecoration(
                            color: MedConnectTokens.brand.withValues(alpha: 0.15),
                            borderRadius: BorderRadius.circular(6),
                          ),
                          child: Text(
                            '${m['measured_value']} ${m['unit'] ?? ''}',
                            style: const TextStyle(
                              fontWeight: FontWeight.bold,
                              color: MedConnectTokens.brand,
                              fontSize: 13,
                            ),
                          ),
                        ),
                      ],
                    ),
                  );
                }),
                const SizedBox(height: 8),
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: Colors.amber.withValues(alpha: 0.1),
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(color: Colors.amber.withValues(alpha: 0.3)),
                  ),
                  child: const Row(
                    children: [
                      Icon(Icons.info_outline, size: 16, color: Colors.amber),
                      SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          'Decision Support Only: All values must be clinically validated against original paperwork before prescribing treatment.',
                          style: TextStyle(fontSize: 11, color: Colors.amber),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                ElevatedButton.icon(
                  onPressed: _saving ? null : _saveAsMedicalRecord,
                  icon: _saving
                      ? const SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2))
                      : const Icon(Icons.save_outlined),
                  label: const Text('Save to My Medical Records'),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: MedConnectTokens.brand,
                    foregroundColor: Colors.white,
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
