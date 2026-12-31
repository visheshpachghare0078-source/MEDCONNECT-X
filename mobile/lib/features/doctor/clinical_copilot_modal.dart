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
    required this.connectionId,
    this.appointmentId,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final String patientId;
  final String patientName;
  final String connectionId;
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
  bool _transcribingAudio = false;
  bool _loadingSummaries = false;
  List<Map<String, dynamic>> _allSummaries = [];
  Map<String, dynamic>? _agentResult;
  Map<String, dynamic>? _audioSoapResult;
  Map<String, dynamic>? _generatedSummary;
  String? _summaryId;
  String? _statusMessage;
  String? _error;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _loadSummaries());
  }

  Future<void> _loadSummaries() async {
    if (!mounted) return;
    setState(() => _loadingSummaries = true);
    try {
      final res = await widget.api.get(
        'patients/${widget.patientId}/clinical-summaries',
        token: widget.token,
      );
      if (mounted && res is List) {
        setState(() {
          _allSummaries = res
              .whereType<Map>()
              .map((item) => Map<String, dynamic>.from(item))
              .toList(growable: false);
        });
      }
    } catch (_) {
      // Keep modal usable even if backend hasn't deployed the list route yet.
    } finally {
      if (mounted) setState(() => _loadingSummaries = false);
    }
  }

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
          'assessment': _assessment.text.trim().isNotEmpty
              ? _assessment.text.trim()
              : null,
          'plan': _plan.text.trim().isNotEmpty ? _plan.text.trim() : null,
        },
      ) as Map;

      if (mounted) {
        final summaryData = Map<String, dynamic>.from(res);
        setState(() {
          _summaryId = summaryData['id'] as String?;
          _generatedSummary = summaryData;
          final returnedAssessment =
              summaryData['assessment']?.toString().trim() ?? '';
          final returnedPlan = summaryData['plan']?.toString().trim() ?? '';
          if (_assessment.text.trim().isEmpty && returnedAssessment.isNotEmpty) {
            _assessment.text = returnedAssessment;
          }
          if (_plan.text.trim().isEmpty && returnedPlan.isNotEmpty) {
            _plan.text = returnedPlan;
          }
          _drafting = false;
          _statusMessage = 'Draft summary generated. Doctor review required.';
        });
        await _loadSummaries();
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
    final source = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Create a consultation draft'),
        content: const Text(
          'Start with a voice message from this care chat or enter a transcript.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Cancel'),
          ),
          OutlinedButton.icon(
            onPressed: () => Navigator.pop(ctx, 'chat_audio'),
            icon: const Icon(Icons.mic_none_rounded),
            label: const Text('Use chat voice note'),
          ),
          FilledButton.icon(
            onPressed: () => Navigator.pop(ctx, 'manual'),
            icon: const Icon(Icons.edit_note_rounded),
            label: const Text('Enter transcript'),
          ),
        ],
      ),
    );
    if (!mounted || source == null) return;

    String? transcript;
    var durationSeconds = 0;
    if (source == 'chat_audio') {
      final selected = await _selectChatVoiceMessage();
      if (!mounted || selected == null) return;
      final consent = await showDialog<bool>(
        context: context,
        builder: (ctx) => AlertDialog(
          icon: const Icon(Icons.privacy_tip_outlined),
          title: const Text('Transcribe this voice message?'),
          content: const Text(
            'The selected audio will be sent to the transcription provider configured for this project. Review the returned transcript for errors before using it in a clinical draft.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx, false),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(ctx, true),
              child: const Text('Transcribe'),
            ),
          ],
        ),
      );
      if (!mounted || consent != true) return;
      durationSeconds =
          (selected['audio_duration_seconds'] as num?)?.toInt() ?? 0;
      setState(() {
        _transcribingAudio = true;
        _error = null;
      });
      try {
        final response = await widget.api.post(
          'connections/${widget.connectionId}/audio-messages/${selected['id']}/transcript',
          token: widget.token,
          body: const {},
        );
        if (response is Map) transcript = response['transcript'] as String?;
      } on ApiException catch (error) {
        if (mounted) setState(() => _error = error.message);
      } catch (_) {
        if (mounted) {
          setState(() => _error = 'Unable to transcribe this voice message.');
        }
      } finally {
        if (mounted) setState(() => _transcribingAudio = false);
      }
      if (transcript == null || !mounted) return;
    } else {
      transcript = await _enterTranscript();
      if (!mounted || transcript == null) return;
    }

    final reviewedTranscript = await _reviewTranscript(transcript);
    if (!mounted ||
        reviewedTranscript == null ||
        reviewedTranscript.length < 10) {
      return;
    }
    final summaryConsent = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Generate a draft SOAP note?'),
        content: const Text(
          'The transcript may be sent to the configured language model to draft the note. If no model is configured, the app uses its local rules-based fallback. A doctor must review and approve the final clinical summary.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(ctx, true),
            child: const Text('Continue'),
          ),
        ],
      ),
    );
    if (!mounted || summaryConsent != true) return;

    setState(() {
      _summarizingAudio = true;
      _error = null;
    });
    try {
      final res = await widget.api.post(
        'ai/audio-consultation-summary',
        token: widget.token,
        body: {
          'transcript': reviewedTranscript,
          'duration_seconds': durationSeconds,
        },
      );
      if (!mounted || res is! Map) return;
      final data = Map<String, dynamic>.from(res);
      final soap = (data['soap_draft'] as Map?) ?? {};
      setState(() {
        _audioSoapResult = data;
        if (_chiefComplaint.text.trim().isEmpty) {
          _chiefComplaint.text = (soap['subjective'] ?? 'Audio Consultation')
              .toString();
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

  Future<Map<String, dynamic>?> _selectChatVoiceMessage() async {
    try {
      final result = await widget.api.get(
        'connections/${widget.connectionId}/messages',
        token: widget.token,
        query: const {'limit': 100},
      );
      final messages =
          (result as List)
              .map((item) => Map<String, dynamic>.from(item as Map))
              .where(
                (message) =>
                    message['is_audio_message'] == true &&
                    message['sender_id'] == widget.patientId,
              )
              .toList()
            ..sort(
              (a, b) => (b['created_at'] as String).compareTo(
                a['created_at'] as String,
              ),
            );
      if (!mounted) return null;
      if (messages.isEmpty) {
        setState(
          () => _error = 'There are no voice messages in this care chat yet.',
        );
        return null;
      }
      return await showModalBottomSheet<Map<String, dynamic>>(
        context: context,
        showDragHandle: true,
        builder: (ctx) => SafeArea(
          child: ListView(
            shrinkWrap: true,
            children: [
              const ListTile(title: Text('Choose a chat voice message')),
              ...messages.map(
                (message) => ListTile(
                  leading: const Icon(Icons.graphic_eq_rounded),
                  title: Text(
                    message['sender_name']?.toString() ?? 'Voice message',
                  ),
                  subtitle: Text(
                    message['body']?.toString() ?? 'Voice message',
                  ),
                  onTap: () => Navigator.pop(ctx, message),
                ),
              ),
            ],
          ),
        ),
      );
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Unable to load chat voice messages.');
      }
    }
    return null;
  }

  Future<String?> _enterTranscript() async {
    final controller = TextEditingController();
    final transcript = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Enter consultation transcript'),
        content: TextField(
          controller: controller,
          minLines: 4,
          maxLines: 8,
          maxLength: 8000,
          decoration: const InputDecoration(
            hintText: 'Paste or type the consultation transcript',
            border: OutlineInputBorder(),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(ctx, controller.text.trim()),
            child: const Text('Review transcript'),
          ),
        ],
      ),
    );
    controller.dispose();
    return transcript;
  }

  Future<String?> _reviewTranscript(String transcript) async {
    final controller = TextEditingController(text: transcript);
    final reviewed = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Review transcript'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Text('Correct recognition errors before creating the draft.'),
            const SizedBox(height: 10),
            TextField(
              controller: controller,
              minLines: 4,
              maxLines: 8,
              maxLength: 8000,
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(ctx, controller.text.trim()),
            child: const Text('Use transcript'),
          ),
        ],
      ),
    );
    controller.dispose();
    return reviewed;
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
                    child: Icon(
                      Icons.note_alt_outlined,
                      color: MedConnectTokens.brand,
                      size: 22,
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'AI Clinical Copilot — ${widget.patientName}',
                          style: const TextStyle(
                            fontWeight: FontWeight.bold,
                            fontSize: 16,
                          ),
                        ),
                        const Text(
                          'Human-In-The-Loop Consultation Synthesis',
                          style: TextStyle(
                            color: Colors.blueGrey,
                            fontSize: 12,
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
              if (_audioSoapResult != null) ...[
                const SizedBox(height: 12),
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: Colors.indigo.withValues(alpha: 0.08),
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(
                      color: Colors.indigo.withValues(alpha: 0.3),
                    ),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'SOAP draft - ${_audioSoapResult!['draft_method'] == 'configured_llm' ? 'AI draft' : 'rules-based draft'}; clinician review required',
                        style: const TextStyle(
                          fontWeight: FontWeight.bold,
                          fontSize: 12.5,
                        ),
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
              if (_generatedSummary != null) ...[
                const SizedBox(height: 12),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: MedConnectTokens.brand.withValues(alpha: 0.08),
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(
                      color: MedConnectTokens.brand.withValues(alpha: 0.4),
                    ),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        _generatedSummary!['is_doctor_approved'] == true
                            ? 'Generated Clinical Summary · Approved'
                            : 'Generated Clinical Summary (Draft · Awaiting Approval)',
                        style: const TextStyle(
                          fontWeight: FontWeight.bold,
                          fontSize: 13,
                        ),
                      ),
                      const SizedBox(height: 6),
                      if ((_generatedSummary!['chief_complaint']?.toString() ?? '')
                          .isNotEmpty)
                        Text(
                          'Chief Complaint: ${_generatedSummary!['chief_complaint']}',
                          style: const TextStyle(fontSize: 12),
                        ),
                      if (_generatedSummary!['symptoms'] is List &&
                          (_generatedSummary!['symptoms'] as List).isNotEmpty) ...[
                        const SizedBox(height: 3),
                        Text(
                          'Symptoms: ${(_generatedSummary!['symptoms'] as List).join(', ')}',
                          style: const TextStyle(fontSize: 12),
                        ),
                      ],
                      if ((_generatedSummary!['medical_history_summary']?.toString() ?? '')
                          .trim()
                          .isNotEmpty) ...[
                        const SizedBox(height: 4),
                        Text(
                          'Summary: ${_generatedSummary!['medical_history_summary']}',
                          style: const TextStyle(fontSize: 12),
                        ),
                      ],
                      if ((_generatedSummary!['assessment']?.toString() ?? '')
                          .trim()
                          .isNotEmpty) ...[
                        const SizedBox(height: 4),
                        Text(
                          'Assessment: ${_generatedSummary!['assessment']}',
                          style: const TextStyle(fontSize: 12),
                        ),
                      ],
                      if ((_generatedSummary!['plan']?.toString() ?? '')
                          .trim()
                          .isNotEmpty) ...[
                        const SizedBox(height: 4),
                        Text(
                          'Plan: ${_generatedSummary!['plan']}',
                          style: const TextStyle(fontSize: 12),
                        ),
                      ],
                      if ((_generatedSummary!['missing_information']?.toString() ?? '')
                          .trim()
                          .isNotEmpty) ...[
                        const SizedBox(height: 4),
                        Text(
                          'Follow-up / Missing Info: ${_generatedSummary!['missing_information']}',
                          style: const TextStyle(fontSize: 12),
                        ),
                      ],
                    ],
                  ),
                ),
              ],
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
                        'Workflow trace; output is not a calibrated confidence score',
                        style: const TextStyle(
                          fontWeight: FontWeight.bold,
                          fontSize: 12.5,
                        ),
                      ),
                      const SizedBox(height: 6),
                      ...((_agentResult!['explainability_trace'] as List? ?? [])
                          .map((step) {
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
                      ...((_agentResult!['recommended_workflow_actions']
                                  as List? ??
                              [])
                          .map(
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
                    border: Border.all(
                      color: Colors.indigo.withValues(alpha: 0.3),
                    ),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'SOAP draft - ${_audioSoapResult!['draft_method'] == 'configured_llm' ? 'AI draft' : 'rules-based draft'}; clinician review required',
                        style: const TextStyle(
                          fontWeight: FontWeight.bold,
                          fontSize: 12.5,
                        ),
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
                    style: const TextStyle(
                      color: MedConnectTokens.brand,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ),
              if (_error != null)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Text(
                    _error!,
                    style: const TextStyle(color: Colors.red),
                  ),
                ),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  if (_summaryId == null) ...[
                    OutlinedButton.icon(
                      onPressed: _runningAgent || _transcribingAudio
                          ? null
                          : _runWorkflowAgent,
                      icon: const Icon(Icons.account_tree_outlined, size: 18),
                      label: Text(
                        _runningAgent ? 'Running Agent…' : 'Agentic Workflow',
                      ),
                    ),
                    OutlinedButton.icon(
                      onPressed: _summarizingAudio || _transcribingAudio
                          ? null
                          : _summarizeAudioConsultation,
                      icon: const Icon(Icons.mic_none_rounded, size: 18),
                      label: Text(
                        _transcribingAudio
                            ? 'Transcribing…'
                            : _summarizingAudio
                            ? 'Summarizing…'
                            : 'Audio SOAP',
                      ),
                    ),
                    FilledButton.icon(
                      onPressed: _drafting ? null : _createDraftSummary,
                      icon: _drafting
                          ? const SizedBox.square(
                              dimension: 16,
                              child: CircularProgressIndicator(
                                strokeWidth: 2,
                                color: Colors.white,
                              ),
                            )
                          : const Icon(Icons.auto_awesome),
                      label: Text(
                        _drafting ? 'Synthesizing…' : 'Synthesize Draft',
                      ),
                    ),
                  ] else
                    FilledButton.icon(
                      onPressed: _approving ? null : _approveSummary,
                      icon: _approving
                          ? const SizedBox.square(
                              dimension: 16,
                              child: CircularProgressIndicator(
                                strokeWidth: 2,
                                color: Colors.white,
                              ),
                            )
                          : const Icon(Icons.check_circle_outline),
                      label: Text(
                        _approving
                            ? 'Signing & Approving…'
                            : 'Clinically Approve & Sign',
                      ),
                    ),
                ],
              ),
              const SizedBox(height: 16),
              const Divider(),
              Row(
                children: [
                  const Expanded(
                    child: Text(
                      'All Generated Summaries',
                      style: TextStyle(
                        fontWeight: FontWeight.bold,
                        fontSize: 13.5,
                      ),
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.refresh_rounded, size: 18),
                    tooltip: 'Refresh summaries',
                    onPressed: _loadingSummaries ? null : _loadSummaries,
                  ),
                ],
              ),
              if (_loadingSummaries)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 8),
                  child: Center(child: CircularProgressIndicator(strokeWidth: 2)),
                )
              else if (_allSummaries.isEmpty)
                const Padding(
                  padding: EdgeInsets.only(bottom: 6),
                  child: Text(
                    'No summaries generated yet for this patient.',
                    style: TextStyle(fontSize: 12),
                  ),
                )
              else
                ..._allSummaries.map((item) {
                  final approved = item['is_doctor_approved'] == true;
                  final symptoms = item['symptoms'] is List
                      ? (item['symptoms'] as List).join(', ')
                      : '';
                  return Container(
                    width: double.infinity,
                    margin: const EdgeInsets.only(bottom: 8),
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: (approved ? Colors.teal : Colors.amber)
                          .withValues(alpha: 0.08),
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(
                        color: (approved ? Colors.teal : Colors.amber)
                            .withValues(alpha: 0.4),
                      ),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Expanded(
                              child: Text(
                                item['chief_complaint']?.toString() ??
                                    'Consultation summary',
                                style: const TextStyle(
                                  fontWeight: FontWeight.bold,
                                  fontSize: 12.5,
                                ),
                              ),
                            ),
                            Text(
                              approved ? 'Approved' : 'Draft',
                              style: TextStyle(
                                fontSize: 11,
                                fontWeight: FontWeight.bold,
                                color: approved ? Colors.teal : Colors.amber.shade800,
                              ),
                            ),
                          ],
                        ),
                        if (symptoms.isNotEmpty)
                          Text('Symptoms: $symptoms', style: const TextStyle(fontSize: 11.5)),
                        if ((item['medical_history_summary']?.toString() ?? '').trim().isNotEmpty)
                          Text('Summary: ${item['medical_history_summary']}', style: const TextStyle(fontSize: 11.5)),
                        if ((item['assessment']?.toString() ?? '').trim().isNotEmpty)
                          Text('Assessment: ${item['assessment']}', style: const TextStyle(fontSize: 11.5)),
                        if ((item['plan']?.toString() ?? '').trim().isNotEmpty)
                          Text('Plan: ${item['plan']}', style: const TextStyle(fontSize: 11.5)),
                        if ((item['missing_information']?.toString() ?? '').trim().isNotEmpty)
                          Text('Follow-up: ${item['missing_information']}', style: const TextStyle(fontSize: 11.5)),
                        if ((item['doctor_notes']?.toString() ?? '').trim().isNotEmpty)
                          Text('Doctor Notes: ${item['doctor_notes']}', style: const TextStyle(fontSize: 11.5)),
                      ],
                    ),
                  );
                }),
            ],
          ),
        ),
      ),
    );
  }
}
