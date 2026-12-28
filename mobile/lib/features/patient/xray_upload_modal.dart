import 'dart:io';
import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';

class XrayUploadModal extends StatefulWidget {
  const XrayUploadModal({
    super.key,
    required this.api,
    required this.token,
  });

  final MedConnectApi api;
  final String token;

  @override
  State<XrayUploadModal> createState() => _XrayUploadModalState();
}

class _XrayUploadModalState extends State<XrayUploadModal> {
  bool _loading = true;
  bool _submitting = false;
  String? _error;
  String? _notice;
  List<Map<String, dynamic>> _doctors = [];
  List<Map<String, dynamic>> _submissions = [];

  String? _selectedRadiologistId;
  DateTime _scanDate = DateTime.now();
  final _notesController = TextEditingController();
  Uint8List? _pickedBytes;
  String? _pickedFileName;

  @override
  void initState() {
    super.initState();
    _loadData();
  }

  @override
  void dispose() {
    _notesController.dispose();
    super.dispose();
  }

  Future<void> _loadData() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final doctors = await widget.api.get('/radiology/doctors', token: widget.token);
      final subs = await widget.api.get('/radiology/submissions', token: widget.token);
      if (!mounted) return;
      setState(() {
        _doctors = List<Map<String, dynamic>>.from((doctors as List?) ?? []);
        _submissions = List<Map<String, dynamic>>.from((subs as List?) ?? []);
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

  Future<void> _pickImage() async {
    final picked = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['png', 'jpg', 'jpeg', 'webp'],
      withData: true,
    );
    if (picked == null || picked.files.isEmpty) return;
    final file = picked.files.first;
    Uint8List? bytes = file.bytes;
    if (bytes == null && file.path != null) {
      bytes = await File(file.path!).readAsBytes();
    }
    if (bytes != null && mounted) {
      setState(() {
        _pickedBytes = bytes;
        _pickedFileName = file.name;
      });
    }
  }

  Future<void> _submit() async {
    if (_pickedBytes == null || _pickedFileName == null || _selectedRadiologistId == null) {
      setState(() => _error = 'Please select a radiologist/doctor and an X-ray image.');
      return;
    }
    setState(() {
      _submitting = true;
      _error = null;
      _notice = null;
    });
    try {
      final bytes = _pickedBytes!;
      final name = _pickedFileName!;
      final lower = name.toLowerCase();
      final contentType = lower.endsWith('.png')
          ? 'image/png'
          : lower.endsWith('.webp')
              ? 'image/webp'
              : 'image/jpeg';
      final dateStr =
          '${_scanDate.year.toString().padLeft(4, '0')}-${_scanDate.month.toString().padLeft(2, '0')}-${_scanDate.day.toString().padLeft(2, '0')}';

      await widget.api.postMultipart(
        path: '/radiology/submissions',
        token: widget.token,
        bytes: bytes,
        filename: name,
        contentType: contentType,
        fields: {
          'assigned_radiologist_id': _selectedRadiologistId!,
          'scan_date': dateStr,
          'scan_type': 'chest_xray',
          if (_notesController.text.trim().isNotEmpty) 'notes': _notesController.text.trim(),
        },
      );
      if (!mounted) return;
      setState(() {
        _pickedBytes = null;
        _pickedFileName = null;
        _notesController.clear();
        _notice = 'Uploaded by Patient · Awaiting radiologist verification.';
      });
      await _loadData();
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Upload Existing X-ray'),
        actions: [IconButton(onPressed: _loadData, icon: const Icon(Icons.refresh))],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                if (_error != null)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 12),
                    child: Text(_error!, style: const TextStyle(color: Colors.red)),
                  ),
                if (_notice != null)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 12),
                    child: Text(_notice!, style: const TextStyle(color: Colors.teal)),
                  ),
                DropdownButtonFormField<String>(
                  initialValue: _selectedRadiologistId,
                  decoration: const InputDecoration(labelText: 'Select Doctor / Radiologist'),
                  items: _doctors
                      .map((d) => DropdownMenuItem(
                            value: d['id'].toString(),
                            child: Text('${d['full_name']} (${d['subtitle'] ?? 'Doctor'})'),
                          ))
                      .toList(),
                  onChanged: (v) => setState(() => _selectedRadiologistId = v),
                ),
                const SizedBox(height: 12),
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Scan Date'),
                  subtitle: Text(
                      '${_scanDate.year}-${_scanDate.month.toString().padLeft(2, '0')}-${_scanDate.day.toString().padLeft(2, '0')}'),
                  trailing: TextButton(
                    onPressed: () async {
                      final picked = await showDatePicker(
                        context: context,
                        initialDate: _scanDate,
                        firstDate: DateTime(2015),
                        lastDate: DateTime.now(),
                      );
                      if (picked != null && mounted) setState(() => _scanDate = picked);
                    },
                    child: const Text('Change'),
                  ),
                ),
                TextField(
                  controller: _notesController,
                  decoration: const InputDecoration(labelText: 'Optional Information'),
                  maxLines: 2,
                ),
                const SizedBox(height: 12),
                OutlinedButton.icon(
                  onPressed: _pickImage,
                  icon: const Icon(Icons.upload_file),
                  label: Text(_pickedFileName == null ? 'Choose Digital X-ray' : _pickedFileName!),
                ),
                const SizedBox(height: 12),
                FilledButton(
                  onPressed: _submitting ? null : _submit,
                  child: Text(_submitting ? 'Uploading...' : 'Submit X-ray'),
                ),
                const Divider(height: 32),
                Text('Previous X-ray Submissions', style: Theme.of(context).textTheme.titleMedium),
                const SizedBox(height: 8),
                if (_submissions.isEmpty)
                  const Text('No previous X-ray submissions.')
                else
                  ..._submissions.map((sub) {
                    final report = sub['report'] as Map<String, dynamic>?;
                    return Card(
                      margin: const EdgeInsets.only(bottom: 12),
                      child: Padding(
                        padding: const EdgeInsets.all(12),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              '${sub['upload_source_label']} · ${sub['scan_date']}',
                              style: const TextStyle(fontWeight: FontWeight.bold),
                            ),
                            Text('Radiologist: ${sub['assigned_radiologist_name']}'),
                            Text('Verification: ${sub['verification_status']} · Review: ${sub['review_status']}'),
                            if (report != null) ...[
                              const Divider(),
                              const Text('Radiologist-Verified Report',
                                  style: TextStyle(fontWeight: FontWeight.bold, color: Colors.teal)),
                              Text('Interpretation: ${report['interpretation']}'),
                              if (report['comments'] != null)
                                Text('Comments: ${report['comments']}'),
                            ] else
                              const Padding(
                                padding: EdgeInsets.only(top: 6),
                                child: Text(
                                  'Awaiting radiologist verification. Final report will appear here once verified.',
                                  style: TextStyle(fontStyle: FontStyle.italic),
                                ),
                              ),
                          ],
                        ),
                      ),
                    );
                  }),
              ],
            ),
    );
  }
}
