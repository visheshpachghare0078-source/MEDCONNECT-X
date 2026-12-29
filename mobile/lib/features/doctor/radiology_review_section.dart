import 'dart:convert';

import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';

class RadiologyReviewSection extends StatefulWidget {
  const RadiologyReviewSection({
    super.key,
    required this.api,
    required this.token,
  });

  final MedConnectApi api;
  final String token;

  @override
  State<RadiologyReviewSection> createState() => _RadiologyReviewSectionState();
}

class _RadiologyReviewSectionState extends State<RadiologyReviewSection> {
  bool _loading = true;
  String? _error;
  String? _notice;

  List<Map<String, dynamic>> _submissions = [];
  List<Map<String, dynamic>> _connections = [];
  List<Map<String, dynamic>> _techSearchResults = [];
  List<Map<String, dynamic>> _connectedPatients = [];
  final _techQueryController = TextEditingController();

  String _sourceFilter = 'all';
  String _statusFilter = 'all';

  @override
  void initState() {
    super.initState();
    _loadAll();
  }

  @override
  void dispose() {
    _techQueryController.dispose();
    super.dispose();
  }

  Future<void> _loadAll() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final params = <String>[];
      if (_sourceFilter != 'all') params.add('upload_source=$_sourceFilter');
      if (_statusFilter != 'all') params.add('review_status=$_statusFilter');
      final qs = params.isEmpty ? '' : '?${params.join('&')}';

      final subs = await widget.api.get('/radiology/submissions$qs', token: widget.token);
      final conns = await widget.api.get('/radiology/connections', token: widget.token);
      final techs = await widget.api.get('/radiology/technicians', token: widget.token);
      final patients = await widget.api.get('/connections', token: widget.token);

      if (!mounted) return;
      setState(() {
        _submissions = List<Map<String, dynamic>>.from((subs as List?) ?? []);
        _connections = List<Map<String, dynamic>>.from((conns as List?) ?? []);
        _techSearchResults = List<Map<String, dynamic>>.from((techs as List?) ?? []);
        _connectedPatients = List<Map<String, dynamic>>.from((patients as List?) ?? [])
            .where((c) => c['status'] == 'accepted')
            .toList();
        _loading = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.toString();
        _loading = false;
      });
    }
  }

  Future<void> _searchTechnicians() async {
    final q = Uri.encodeQueryComponent(_techQueryController.text.trim());
    final techs = await widget.api.get('/radiology/technicians?query=$q', token: widget.token);
    if (!mounted) return;
    setState(() {
      _techSearchResults = List<Map<String, dynamic>>.from((techs as List?) ?? []);
    });
  }

  Future<void> _sendConnectionRequest(String techId) async {
    try {
      await widget.api.post(
        '/radiology/connections',
        token: widget.token,
        body: {'technician_id': techId},
      );
      if (!mounted) return;
      setState(() => _notice = 'Technician connection request sent.');
      await _loadAll();
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = e.toString());
    }
  }

  Future<void> _actOnConnection(String connId, String action) async {
    try {
      await widget.api.post(
        '/radiology/connections/$connId/action',
        token: widget.token,
        body: {'action': action},
      );
      if (!mounted) return;
      setState(() => _notice = 'Connection updated ($action).');
      await _loadAll();
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = e.toString());
    }
  }

  Future<void> _authorizePatientDialog(String techId, String techName) async {
    if (_connectedPatients.isEmpty) {
      setState(() => _error = 'No accepted patient care connections available to authorize.');
      return;
    }
    String? selectedPatientId = _connectedPatients.first['patient_id']?.toString();
    await showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('Authorize Patient for $techName'),
        content: DropdownButtonFormField<String>(
          initialValue: selectedPatientId,
          items: _connectedPatients
              .map((p) => DropdownMenuItem(
                    value: p['patient_id'].toString(),
                    child: Text((p['patient_name'] ?? p['patient_id']).toString()),
                  ))
              .toList(),
          onChanged: (v) => selectedPatientId = v,
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
          FilledButton(
            onPressed: () async {
              if (selectedPatientId == null) return;
              Navigator.pop(ctx);
              await widget.api.post(
                '/radiology/case-authorizations',
                token: widget.token,
                body: {
                  'technician_id': techId,
                  'patient_id': selectedPatientId,
                  'scan_type': 'chest_xray',
                },
              );
              if (mounted) {
                setState(() => _notice = 'Patient authorized for technician upload.');
              }
            },
            child: const Text('Authorize'),
          ),
        ],
      ),
    );
  }

  Future<void> _openReviewDialog(String submissionId) async {
    final detail =
        Map<String, dynamic>.from(await widget.api.get('/radiology/submissions/$submissionId', token: widget.token));
    if (!mounted) return;

    final existingReport = detail['report'] as Map<String, dynamic>?;
    final interpController =
        TextEditingController(text: existingReport?['interpretation']?.toString() ?? '');
    final commentsController =
        TextEditingController(text: existingReport?['comments']?.toString() ?? '');
    final ai = detail['ai_screening'] as Map<String, dynamic>?;
    final findings = List<Map<String, dynamic>>.from((ai?['findings'] as List?) ?? []);
    final selectedFindings = <String>{
      ...List<String>.from((existingReport?['confirmed_findings'] as List?) ?? []),
    };
    final highlightedB64 = ai?['highlighted_image_base64'] as String?;
    final highlightedRegionB64 = ai?['highlighted_region_image_base64'] as String?;

    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          title: Text('Radiology Review · ${detail['patient_name']}'),
          content: SizedBox(
            width: 480,
            child: SingleChildScrollView(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('${detail['upload_source_label']} · Scan Date: ${detail['scan_date']}'),
                  if (detail['duplicate_warning'] == true)
                    Container(
                      margin: const EdgeInsets.symmetric(vertical: 8),
                      padding: const EdgeInsets.all(8),
                      color: Colors.amber.shade100,
                      child: const Text(
                        'Duplicate-submission warning: an identical scan image already exists for this patient.',
                      ),
                    ),
                  if (detail['image_download_url'] != null)
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 8),
                      child: Image.network(
                        detail['image_download_url'].toString(),
                        height: 200,
                        fit: BoxFit.contain,
                        errorBuilder: (_, _, _) => const Text('Unable to preview X-ray image.'),
                      ),
                    ),
                  if (highlightedB64 != null && highlightedB64.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    const Text(
                      'AI Grad-CAM Highlight (Experimental)',
                      style: TextStyle(fontWeight: FontWeight.bold),
                    ),
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 6),
                      child: Image.memory(
                        base64Decode(highlightedB64),
                        height: 200,
                        fit: BoxFit.contain,
                      ),
                    ),
                  ],
                  if (highlightedRegionB64 != null && highlightedRegionB64.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    const Text(
                      'Highlighted Region Crop with Arrow (Experimental)',
                      style: TextStyle(fontWeight: FontWeight.bold),
                    ),
                    const Text(
                      'Arrow marks peak experimental model attention — not a confirmed diagnosis. Radiologist verification required.',
                      style: TextStyle(fontSize: 11),
                    ),
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 6),
                      child: Image.memory(
                        base64Decode(highlightedRegionB64),
                        height: 180,
                        fit: BoxFit.contain,
                      ),
                    ),
                  ],
                  if (ai != null) ...[
                    Text('AI Screening (${ai['model_name']})',
                        style: const TextStyle(fontWeight: FontWeight.bold)),
                    Text(ai['message']?.toString() ?? ''),
                    ...findings.take(6).map((f) {
                      final label = f['label'].toString();
                      final score = f['score'].toString();
                      return CheckboxListTile(
                        dense: true,
                        contentPadding: EdgeInsets.zero,
                        title: Text('$label (score: $score)'),
                        value: selectedFindings.contains(label),
                        onChanged: (checked) {
                          setDialogState(() {
                            if (checked == true) {
                              selectedFindings.add(label);
                            } else {
                              selectedFindings.remove(label);
                            }
                          });
                        },
                      );
                    }),
                  ],
                  TextField(
                    controller: interpController,
                    decoration: const InputDecoration(labelText: 'Radiologist Interpretation *'),
                    maxLines: 3,
                  ),
                  TextField(
                    controller: commentsController,
                    decoration: const InputDecoration(labelText: 'Comments / Observations'),
                    maxLines: 2,
                  ),
                ],
              ),
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
            FilledButton(
              onPressed: () async {
                if (interpController.text.trim().length < 3) return;
                Navigator.pop(ctx);
                await widget.api.post(
                  '/radiology/submissions/$submissionId/report',
                  token: widget.token,
                  body: {
                    'confirmed_findings': selectedFindings.toList(),
                    'interpretation': interpController.text.trim(),
                    'comments': commentsController.text.trim().isEmpty
                        ? null
                        : commentsController.text.trim(),
                  },
                );
                if (mounted) {
                  setState(() => _notice = 'Verified radiology report submitted.');
                  await _loadAll();
                }
              },
              child: const Text('Verify & Submit Report'),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) {
      return const Center(child: CircularProgressIndicator());
    }

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        if (_error != null)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Text(_error!, style: const TextStyle(color: Colors.red)),
          ),
        if (_notice != null)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Text(_notice!, style: const TextStyle(color: Colors.teal)),
          ),
        Text('Radiology Review Inbox', style: Theme.of(context).textTheme.titleLarge),
        const SizedBox(height: 8),
        Wrap(
          spacing: 8,
          children: [
            DropdownButton<String>(
              value: _sourceFilter,
              items: const [
                DropdownMenuItem(value: 'all', child: Text('All Sources')),
                DropdownMenuItem(value: 'patient', child: Text('Uploaded by Patient')),
                DropdownMenuItem(value: 'technician', child: Text('Uploaded by Technician')),
              ],
              onChanged: (v) {
                if (v != null) {
                  _sourceFilter = v;
                  _loadAll();
                }
              },
            ),
            DropdownButton<String>(
              value: _statusFilter,
              items: const [
                DropdownMenuItem(value: 'all', child: Text('All Statuses')),
                DropdownMenuItem(value: 'pending_review', child: Text('Pending Review')),
                DropdownMenuItem(value: 'verified', child: Text('Verified')),
              ],
              onChanged: (v) {
                if (v != null) {
                  _statusFilter = v;
                  _loadAll();
                }
              },
            ),
          ],
        ),
        const SizedBox(height: 8),
        if (_submissions.isEmpty)
          const Text('No X-ray submissions match the selected filters.')
        else
          ..._submissions.map((sub) => Card(
                child: ListTile(
                  title: Text('${sub['patient_name']} · ${sub['scan_type']}'),
                  subtitle: Text(
                    '${sub['upload_source_label']} · ${sub['scan_date']}\n'
                    'AI: ${sub['ai_status']} · Review: ${sub['review_status']}'
                    '${sub['duplicate_warning'] == true ? ' · DUPLICATE WARNING' : ''}',
                  ),
                  isThreeLine: true,
                  trailing: FilledButton(
                    onPressed: () => _openReviewDialog(sub['id'].toString()),
                    child: Text(sub['review_status'] == 'verified' ? 'View' : 'Review'),
                  ),
                ),
              )),
        const Divider(height: 32),
        Text('Manage Radiology Technicians', style: Theme.of(context).textTheme.titleLarge),
        const SizedBox(height: 8),
        ..._connections.map((c) {
          final status = c['status'].toString();
          return Card(
            child: ListTile(
              title: Text((c['technician_name'] ?? 'Technician').toString()),
              subtitle: Text('${c['technician_diagnostic_centre']} · Status: $status'),
              trailing: status == 'pending' && c['initiated_by'] == 'technician'
                  ? Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        TextButton(
                          onPressed: () => _actOnConnection(c['id'].toString(), 'accept'),
                          child: const Text('Accept'),
                        ),
                        TextButton(
                          onPressed: () => _actOnConnection(c['id'].toString(), 'reject'),
                          child: const Text('Reject'),
                        ),
                      ],
                    )
                  : status == 'active'
                      ? Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            TextButton(
                              onPressed: () => _authorizePatientDialog(
                                c['technician_id'].toString(),
                                c['technician_name'].toString(),
                              ),
                              child: const Text('Authorize Patient'),
                            ),
                            TextButton(
                              onPressed: () => _actOnConnection(c['id'].toString(), 'disconnect'),
                              child: const Text('Disconnect'),
                            ),
                          ],
                        )
                      : Chip(label: Text(status)),
            ),
          );
        }),
        const SizedBox(height: 12),
        Row(
          children: [
            Expanded(
              child: TextField(
                controller: _techQueryController,
                decoration: const InputDecoration(labelText: 'Search verified technicians'),
              ),
            ),
            IconButton(onPressed: _searchTechnicians, icon: const Icon(Icons.search)),
          ],
        ),
        ..._techSearchResults.map((t) => Card(
              child: ListTile(
                title: Text((t['full_name'] ?? 'Technician').toString()),
                subtitle: Text('${t['qualification']} · ${t['diagnostic_centre']}'),
                trailing: OutlinedButton(
                  onPressed: () => _sendConnectionRequest(t['user_id'].toString()),
                  child: const Text('Connect'),
                ),
              ),
            )),
      ],
    );
  }
}
