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
              Row(
                children: [
                  if (_summaryId == null)
                    Expanded(
                      child: FilledButton.icon(
                        onPressed: _drafting ? null : _createDraftSummary,
                        icon: _drafting
                            ? const SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                            : const Icon(Icons.auto_awesome),
                        label: Text(_drafting ? 'Synthesizing…' : 'Synthesize Draft'),
                      ),
                    )
                  else
                    Expanded(
                      child: FilledButton.icon(
                        onPressed: _approving ? null : _approveSummary,
                        icon: _approving
                            ? const SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                            : const Icon(Icons.check_circle_outline),
                        label: Text(_approving ? 'Signing & Approving…' : 'Clinically Approve & Sign'),
                      ),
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
