import 'dart:io';
import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';

class TechnicianDashboard extends StatefulWidget {
  const TechnicianDashboard({
    super.key,
    required this.api,
    required this.token,
    required this.user,
    required this.onSignOut,
  });

  final MedConnectApi api;
  final String token;
  final Map<String, dynamic> user;
  final VoidCallback onSignOut;

  @override
  State<TechnicianDashboard> createState() => _TechnicianDashboardState();
}

class _TechnicianDashboardState extends State<TechnicianDashboard> {
  int _tabIndex = 0;
  bool _loading = true;
  bool _submitting = false;
  String? _error;
  String? _notice;

  List<Map<String, dynamic>> _doctors = [];
  List<Map<String, dynamic>> _connections = [];
  List<Map<String, dynamic>> _authorizations = [];
  List<Map<String, dynamic>> _submissions = [];

  String? _selectedPatientId;
  String? _selectedRadiologistId;
  String _scanType = 'chest_xray';
  DateTime _scanDate = DateTime.now();
  final _notesController = TextEditingController();
  Uint8List? _pickedBytes;
  String? _pickedFileName;

  @override
  void initState() {
    super.initState();
    _loadAll();
  }

  @override
  void dispose() {
    _notesController.dispose();
    super.dispose();
  }

  Future<void> _loadAll() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final doctors = await widget.api.get('/radiology/doctors', token: widget.token);
      final conns = await widget.api.get('/radiology/connections', token: widget.token);
      final auths = await widget.api.get('/radiology/case-authorizations', token: widget.token);
      final subs = await widget.api.get('/radiology/submissions', token: widget.token);
      if (!mounted) return;
      setState(() {
        _doctors = List<Map<String, dynamic>>.from((doctors as List?) ?? []);
        _connections = List<Map<String, dynamic>>.from((conns as List?) ?? []);
        _authorizations = List<Map<String, dynamic>>.from((auths as List?) ?? []);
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

  Future<void> _requestConnection(String doctorId) async {
    setState(() {
      _error = null;
      _notice = null;
    });
    try {
      await widget.api.post(
        '/radiology/connections',
        token: widget.token,
        body: {'doctor_id': doctorId},
      );
      if (!mounted) return;
      setState(() => _notice = 'Connection request sent. Waiting for doctor approval.');
      await _loadAll();
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = e.toString());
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

  Future<void> _submitXray() async {
    if (_pickedBytes == null || _pickedFileName == null || _selectedPatientId == null || _selectedRadiologistId == null) {
      setState(() => _error = 'Select an authorized patient, radiologist, and X-ray image.');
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
          'patient_id': _selectedPatientId!,
          'scan_date': dateStr,
          'scan_type': _scanType,
          if (_notesController.text.trim().isNotEmpty) 'notes': _notesController.text.trim(),
        },
      );
      if (!mounted) return;
      setState(() {
        _pickedBytes = null;
        _pickedFileName = null;
        _notesController.clear();
        _notice = 'X-ray submitted (Uploaded by Technician).';
        _tabIndex = 2;
      });
      await _loadAll();
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final activeConns = _connections.where((c) => c['status'] == 'active').toList();
    final fullName = (widget.user['full_name'] ?? 'Radiology Technician').toString();

    return Scaffold(
      appBar: AppBar(
        title: Text('Technician · $fullName'),
        actions: [
          IconButton(onPressed: _loadAll, icon: const Icon(Icons.refresh)),
          IconButton(onPressed: widget.onSignOut, icon: const Icon(Icons.logout)),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : Column(
              children: [
                if (_error != null)
                  MaterialBanner(
                    content: Text(_error!),
                    actions: [
                      TextButton(
                        onPressed: () => setState(() => _error = null),
                        child: const Text('Dismiss'),
                      ),
                    ],
                  ),
                if (_notice != null)
                  Container(
                    width: double.infinity,
                    color: Colors.teal.shade50,
                    padding: const EdgeInsets.all(10),
                    child: Text(_notice!, style: TextStyle(color: Colors.teal.shade900)),
                  ),
                Expanded(
                  child: IndexedStack(
                    index: _tabIndex,
                    children: [
                      _buildConnectionsTab(activeConns),
                      _buildUploadTab(activeConns),
                      _buildSubmissionsTab(),
                    ],
                  ),
                ),
              ],
            ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tabIndex,
        onDestinationSelected: (i) => setState(() => _tabIndex = i),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.medical_services_outlined), label: 'Radiologists'),
          NavigationDestination(icon: Icon(Icons.upload_file), label: 'Upload X-ray'),
          NavigationDestination(icon: Icon(Icons.assignment_outlined), label: 'Submissions'),
        ],
      ),
    );
  }

  Widget _buildConnectionsTab(List<Map<String, dynamic>> activeConns) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Text('Connected Radiologists (${activeConns.length})',
            style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        if (activeConns.isEmpty)
          const Text('No active radiologist connections yet.')
        else
          ...activeConns.map((c) => Card(
                child: ListTile(
                  leading: const Icon(Icons.verified_user),
                  title: Text((c['doctor_name'] ?? 'Doctor').toString()),
                  subtitle: Text('Status: ${c['status']}'),
                ),
              )),
        const Divider(height: 28),
        Text('Available Radiologists', style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        ..._doctors.map((doc) {
          final docId = doc['id'].toString();
          final existing = _connections.where((c) => c['doctor_id'] == docId).toList();
          final status = existing.isNotEmpty ? existing.first['status'].toString() : null;
          return Card(
            child: ListTile(
              title: Text((doc['full_name'] ?? 'Doctor').toString()),
              subtitle: Text((doc['subtitle'] ?? 'Radiology').toString()),
              trailing: status != null
                  ? Chip(label: Text(status))
                  : FilledButton(
                      onPressed: () => _requestConnection(docId),
                      child: const Text('Connect'),
                    ),
            ),
          );
        }),
      ],
    );
  }

  Widget _buildUploadTab(List<Map<String, dynamic>> activeConns) {
    final authorizedPatients = <String, String>{};
    for (final a in _authorizations) {
      authorizedPatients[a['patient_id'].toString()] =
          (a['patient_name'] ?? a['patient_id']).toString();
    }

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        const Text(
          'Restricted Technician Upload: only explicitly authorized patients and connected radiologists are available.',
        ),
        const SizedBox(height: 16),
        DropdownButtonFormField<String>(
          initialValue: _selectedPatientId,
          decoration: const InputDecoration(labelText: 'Authorized Patient'),
          items: authorizedPatients.entries
              .map((e) => DropdownMenuItem(value: e.key, child: Text(e.value)))
              .toList(),
          onChanged: (v) => setState(() => _selectedPatientId = v),
        ),
        const SizedBox(height: 12),
        DropdownButtonFormField<String>(
          initialValue: _selectedRadiologistId,
          decoration: const InputDecoration(labelText: 'Connected Radiologist'),
          items: activeConns
              .map((c) => DropdownMenuItem(
                    value: c['doctor_id'].toString(),
                    child: Text((c['doctor_name'] ?? 'Radiologist').toString()),
                  ))
              .toList(),
          onChanged: (v) => setState(() => _selectedRadiologistId = v),
        ),
        const SizedBox(height: 12),
        DropdownButtonFormField<String>(
          initialValue: _scanType,
          decoration: const InputDecoration(labelText: 'Scan Type'),
          items: const [
            DropdownMenuItem(value: 'chest_xray', child: Text('Chest X-ray')),
            DropdownMenuItem(value: 'ct', child: Text('CT (Radiologist Review Only)')),
            DropdownMenuItem(value: 'mri', child: Text('MRI (Radiologist Review Only)')),
          ],
          onChanged: (v) {
            if (v != null) setState(() => _scanType = v);
          },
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
          decoration: const InputDecoration(labelText: 'Clinical / Scan Notes (optional)'),
          maxLines: 2,
        ),
        const SizedBox(height: 12),
        OutlinedButton.icon(
          onPressed: _pickImage,
          icon: const Icon(Icons.image),
          label: Text(_pickedFileName == null ? 'Select Digital X-ray Image' : _pickedFileName!),
        ),
        const SizedBox(height: 16),
        FilledButton(
          onPressed: _submitting ? null : _submitXray,
          child: Text(_submitting ? 'Submitting...' : 'Submit X-ray'),
        ),
      ],
    );
  }

  Widget _buildSubmissionsTab() {
    if (_submissions.isEmpty) {
      return const Center(child: Text('No X-ray submissions yet.'));
    }
    return ListView.builder(
      padding: const EdgeInsets.all(16),
      itemCount: _submissions.length,
      itemBuilder: (context, index) {
        final item = _submissions[index];
        return Card(
          child: ListTile(
            title: Text('${item['patient_name']} · ${item['scan_type']}'),
            subtitle: Text(
              '${item['upload_source_label']} · Date: ${item['scan_date']}\n'
              'Radiologist: ${item['assigned_radiologist_name']} · Review: ${item['review_status']}',
            ),
            isThreeLine: true,
          ),
        );
      },
    );
  }
}
