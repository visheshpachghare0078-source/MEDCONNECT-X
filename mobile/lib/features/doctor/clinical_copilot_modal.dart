import 'package:flutter/material.dart';
import '../../services/medconnect_api.dart';
import '../../theme/medconnect_design_system.dart';
import '../../widgets/glass_components.dart';

class ClinicalCopilotModal extends StatefulWidget {
  const ClinicalCopilotModal({
    required this.api,
    required this.token,
    required this.patientId,
    required this.patientName,
    this.appointmentId,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final String patientId;
  final String patientName;
  final String? appointmentId;

  @override
  State<ClinicalCopilotModal> createState() => _ClinicalCopilotModalState();
}

class _ClinicalCopilotModalState extends State<ClinicalCopilotModal> {
  final _chiefComplaint = TextEditingController();
  final _symptoms = TextEditingController();
  final _assessment = TextEditingController();
  final _plan = TextEditingController();
  final _doctorNotes = TextEditingController();

  bool _drafting = false;
  bool _approving = false;
  bool _runningAgent = false;
  bool _summarizingAudio = false;
  Map<String, dynamic>? _agentResult;
  Map<String, dynamic>? _audioSoapResult;
  String? _summaryId;
  String? _statusMessage;
  String? _error;

  @override
  void dispose() {
    _chiefComplaint.dispose();
    _symptoms.dispose();
    _assessment.dispose();
    _plan.dispose();
    _doctorNotes.dispose();
    super.dispose();
  }

  Future<void> _createDraftSummary() async {
    final complaint = _chiefComplaint.text.trim();
    if (complaint.isEmpty) return;

    setState(() {
      _drafting = true;
      _error = null;
    });

    try {
      final symptomItems = _symptoms.text
          .split(',')
          .map((s) => s.trim())
          .where((s) => s.isNotEmpty)
          .toList();

      final res = await widget.api.post(
        'clinical-summaries',
        token: widget.token,
        body: {
          'patient_id': widget.patientId,
          'appointment_id': widget.appointmentId,
          'chief_complaint': complaint,
          'symptoms': symptomItems,
          'assessment': _assessment.text.trim().isNotEmpty ? _assessment.text.trim() : null,
          'plan': _plan.text.trim().isNotEmpty ? _plan.text.trim() : null,
        },
      ) as Map;

      if (mounted) {
        setState(() {
          _summaryId = res['id'] as String?;
          _drafting = false;
          _statusMessage = 'Draft summary generated. Doctor review required.';
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() {
          _error = 'Unable to generate draft clinical summary.';
          _drafting = false;
        });
      }
    }
  }

  Future<void> _runWorkflowAgent() async {
    final statement = [
      _chiefComplaint.text.trim(),
      _symptoms.text.trim(),
    ].where((s) => s.isNotEmpty).join('. ');
    if (statement.length < 3) {
      setState(() => _error = 'Enter a chief complaint or symptoms first.');
      return;
    }
    setState(() {
      _runningAgent = true;
      _error = null;
    });
    try {
      final res = await widget.api.post(
        'ai/workflow-agent',
        token: widget.token,
        body: {'statement': statement},
      );
      if (!mounted || res is! Map) return;
      final data = Map<String, dynamic>.from(res);
      setState(() {
        _agentResult = data;
        final intake = data['intake'] as Map?;
        final extracted = (intake?['symptoms'] as List? ?? [])
            .map((s) => (s as Map)['name']?.toString() ?? '')
            .where((n) => n.isNotEmpty)
            .toList();
        if (_symptoms.text.trim().isEmpty && extracted.isNotEmpty) {
          _symptoms.text = extracted.join(', ');
        }
        final actions = (data['recommended_workflow_actions'] as List? ?? []);
        if (_plan.text.trim().isEmpty && actions.isNotEmpty) {
          _plan.text = actions.join(' ');
        }
      });
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Unable to run clinical workflow agent.');
      }
    } finally {
      if (mounted) setState(() => _runningAgent = false);
    }
  }

  Future<void> _summarizeAudioConsultation() async {
    final transcriptController = TextEditingController();
    final transcript = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Audio Consultation Transcript'),
        content: TextField(
          controller: transcriptController,
          maxLines: 5,
          decoration: const InputDecoration(
            hintText: 'Paste audio consultation transcript or voice note…',
            border: OutlineInputBorder(),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(ctx).pop(transcriptController.text.trim()),
            child: const Text('Generate SOAP'),
          ),
        ],
      ),
    );
    transcriptController.dispose();
    if (transcript == null || transcript.length < 10) return;

    setState(() {
      _summarizingAudio = true;
      _error = null;
    });
    try {
      final res = await widget.api.post(
        'ai/audio-consultation-summary',
        token: widget.token,
        body: {'transcript': transcript, 'duration_seconds': 300},
      );
      if (!mounted || res is! Map) return;
      final data = Map<String, dynamic>.from(res);
      final soap = (data['soap_draft'] as Map?) ?? {};
      setState(() {
        _audioSoapResult = data;
        if (_chiefComplaint.text.trim().isEmpty) {
          _chiefComplaint.text = (soap['subjective'] ?? 'Audio Consultation').toString();
        }
        final symptoms = (data['extracted_symptoms'] as List? ?? []);
        if (_symptoms.text.trim().isEmpty && symptoms.isNotEmpty) {
          _symptoms.text = symptoms.join(', ');
        }
        if (_assessment.text.trim().isEmpty && soap['assessment'] != null) {
          _assessment.text = soap['assessment'].toString();
        }
        final plan = (soap['plan'] as List? ?? []);
        if (_plan.text.trim().isEmpty && plan.isNotEmpty) {
          _plan.text = plan.join(' ');
        }
      });
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Unable to summarize audio consultation.');
      }
    } finally {
      if (mounted) setState(() => _summarizingAudio = false);
    }
  }

  Future<void> _approveSummary() async {
    if (_summaryId == null) return;
    setState(() => _approving = true);

    try {
      await widget.api.patch(
        'clinical-summaries/$_summaryId/approve',
        token: widget.token,
        body: {
          'doctor_notes': _doctorNotes.text.trim(),
          'revised_assessment': _assessment.text.trim(),
          'revised_plan': _plan.text.trim(),
        },
      );
      if (mounted) {
        setState(() {
          _approving = false;
          _statusMessage = 'Clinical summary formally approved and signed.';
        });
        Future.delayed(const Duration(milliseconds: 1200), () {
          if (mounted) Navigator.of(context).pop();
        });
      }
    } catch (_) {
      if (mounted) setState(() => _approving = false);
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
                      color: MedConnectTokens.brand.withValues(alpha: 0.12),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Icon(Icons.note_alt_outlined, color: MedConnectTokens.brand, size: 22),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'AI Clinical Copilot — ${widget.patientName}',
                          style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
                        ),
                        const Text(
                          'Human-In-The-Loop Consultation Synthesis',
                          style: TextStyle(color: Colors.blueGrey, fontSize: 12),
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
              if (_audioSoapResult != null) ...[
                const SizedBox(height: 12),
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: Colors.indigo.withValues(alpha: 0.08),
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: Colors.indigo.withValues(alpha: 0.3)),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Audio SOAP Draft (${(((_audioSoapResult!['confidence'] as num?) ?? 0.8) * 100).round()}% confidence)',
                        style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 12.5),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        'S: ${(_audioSoapResult!['soap_draft'] as Map?)?['subjective'] ?? ''}',
                        style: const TextStyle(fontSize: 11.5),
                      ),
                      Text(
                        'O: ${(_audioSoapResult!['soap_draft'] as Map?)?['objective'] ?? ''}',
                        style: const TextStyle(fontSize: 11.5),
                      ),
                    ],
                  ),
                ),
              ],
              const SizedBox(height: 16),
              TextField(
                controller: _chiefComplaint,
                decoration: const InputDecoration(
                  labelText: 'Chief Complaint',
                  border: OutlineInputBorder(),
                  hintText: 'e.g., Acute migraine and photophobia',
                ),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: _symptoms,
                decoration: const InputDecoration(
                  labelText: 'Symptoms (comma separated)',
                  border: OutlineInputBorder(),
                  hintText: 'Headache, Nausea, Sensitivity to light',
                ),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: _assessment,
                maxLines: 2,
                decoration: const InputDecoration(
                  labelText: 'Clinical Assessment (Draft)',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: _plan,
                maxLines: 2,
                decoration: const InputDecoration(
                  labelText: 'Management Plan (Draft)',
                  border: OutlineInputBorder(),
                ),
              ),
              if (_summaryId != null) ...[
                const SizedBox(height: 12),
                TextField(
                  controller: _doctorNotes,
                  decoration: const InputDecoration(
                    labelText: 'Doctor Verification & Approval Notes',
                    border: OutlineInputBorder(),
                  ),
                ),
              ],
              if (_agentResult != null) ...[
                const SizedBox(height: 12),
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: MedConnectTokens.brand.withValues(alpha: 0.08),
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(
                      color: MedConnectTokens.brand.withValues(alpha: 0.3),
                    ),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Agentic Workflow Trace (${(((_agentResult!['confidence'] as num?) ?? 0.8) * 100).round()}% confidence)',
                        style: const TextStyle(
                          fontWeight: FontWeight.bold,
                          fontSize: 12.5,
                        ),
                      ),
                      const SizedBox(height: 6),
                      ...((_agentResult!['explainability_trace'] as List? ?? []).map((step) {
                        final s = step as Map;
                        return Padding(
                          padding: const EdgeInsets.only(bottom: 3),
                          child: Text(
                            'Step ${s['step']} [${s['tool']}]: ${s['output_summary']}',
                            style: const TextStyle(fontSize: 11.5),
                          ),
                        );
                      })),
                      const SizedBox(height: 4),
                      ...((_agentResult!['recommended_workflow_actions'] as List? ?? []).map(
                        (a) => Text(
                          '→ $a',
                          style: const TextStyle(
                            fontSize: 11.5,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      )),
                    ],
                  ),
                ),
              ],
              if (_audioSoapResult != null) ...[
                const SizedBox(height: 12),
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: Colors.indigo.withValues(alpha: 0.08),
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: Colors.indigo.withValues(alpha: 0.3)),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Audio SOAP Draft (${(((_audioSoapResult!['confidence'] as num?) ?? 0.8) * 100).round()}% confidence)',
                        style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 12.5),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        'S: ${(_audioSoapResult!['soap_draft'] as Map?)?['subjective'] ?? ''}',
                        style: const TextStyle(fontSize: 11.5),
                      ),
                      Text(
                        'O: ${(_audioSoapResult!['soap_draft'] as Map?)?['objective'] ?? ''}',
                        style: const TextStyle(fontSize: 11.5),
                      ),
                    ],
                  ),
                ),
              ],
              const SizedBox(height: 16),
              if (_statusMessage != null)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Text(
                    _statusMessage!,
                    style: const TextStyle(color: MedConnectTokens.brand, fontWeight: FontWeight.bold),
                  ),
                ),
              if (_error != null)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Text(_error!, style: const TextStyle(color: Colors.red)),
                ),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  if (_summaryId == null) ...[
                    OutlinedButton.icon(
                      onPressed: _runningAgent ? null : _runWorkflowAgent,
                      icon: const Icon(Icons.account_tree_outlined, size: 18),
                      label: Text(_runningAgent ? 'Running Agent…' : 'Agentic Workflow'),
                    ),
                    OutlinedButton.icon(
                      onPressed: _summarizingAudio ? null : _summarizeAudioConsultation,
                      icon: const Icon(Icons.mic_none_rounded, size: 18),
                      label: Text(_summarizingAudio ? 'Summarizing…' : 'Audio SOAP'),
                    ),
                    FilledButton.icon(
                      onPressed: _drafting ? null : _createDraftSummary,
                      icon: _drafting
                          ? const SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                          : const Icon(Icons.auto_awesome),
                      label: Text(_drafting ? 'Synthesizing…' : 'Synthesize Draft'),
                    ),
                  ] else
                    FilledButton.icon(
                      onPressed: _approving ? null : _approveSummary,
                      icon: _approving
                          ? const SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                          : const Icon(Icons.check_circle_outline),
                      label: Text(_approving ? 'Signing & Approving…' : 'Clinically Approve & Sign'),
                    ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
