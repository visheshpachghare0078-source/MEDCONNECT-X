import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../services/medconnect_api.dart';

class XrayScreeningScreen extends StatefulWidget {
  const XrayScreeningScreen({
    required this.api,
    required this.token,
    required this.connections,
    required this.isRadiologist,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final List<Map<String, dynamic>> connections;
  final bool isRadiologist;

  @override
  State<XrayScreeningScreen> createState() => _XrayScreeningScreenState();
}

class _XrayScreeningScreenState extends State<XrayScreeningScreen> {
  String? _patientId;
  Uint8List? _imageBytes;
  String? _filename;
  String? _contentType;
  List<Map<String, dynamic>> _studies = [];
  Map<String, dynamic>? _selectedStudy;
  String? _imageUrl;
  final _findingsController = TextEditingController();
  final _interpretationController = TextEditingController();
  final _commentsController = TextEditingController();
  bool _loading = false;
  bool _busy = false;
  String? _error;
  int _historyRequestId = 0;
  int _imageLinkRequestId = 0;

  List<Map<String, dynamic>> get _acceptedConnections => widget.connections
      .where((connection) => connection['status'] == 'accepted')
      .toList(growable: false);

  @override
  void initState() {
    super.initState();
    if (_acceptedConnections.isNotEmpty) {
      _patientId = _acceptedConnections.first['patient_id'] as String?;
      WidgetsBinding.instance.addPostFrameCallback((_) => _loadStudies());
    }
  }

  @override
  void didUpdateWidget(covariant XrayScreeningScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    final validIds = _acceptedConnections
        .map((connection) => connection['patient_id'] as String)
        .toSet();
    if (!validIds.contains(_patientId)) {
      _patientId = validIds.isEmpty
          ? null
          : _acceptedConnections.first['patient_id'] as String?;
      _studies = [];
      _selectedStudy = null;
      if (_patientId != null) {
        WidgetsBinding.instance.addPostFrameCallback((_) => _loadStudies());
      }
    }
  }

  @override
  void dispose() {
    _findingsController.dispose();
    _interpretationController.dispose();
    _commentsController.dispose();
    super.dispose();
  }

  Future<void> _pickImage() async {
    setState(() => _error = null);
    FilePickerResult? result;
    try {
      result = await FilePicker.platform.pickFiles(
        type: FileType.custom,
        allowedExtensions: const ['jpg', 'jpeg', 'png'],
        withData: true,
      );
    } on PlatformException {
      if (mounted) setState(() => _error = 'Could not open the image picker.');
      return;
    }
    if (result == null || result.files.isEmpty) return;
    final file = result.files.first;
    final bytes = file.bytes;
    final extension = file.extension?.toLowerCase();
    if (bytes == null || !{'jpg', 'jpeg', 'png'}.contains(extension)) {
      setState(() => _error = 'Choose a readable JPEG or PNG image.');
      return;
    }
    setState(() {
      _imageBytes = bytes;
      _filename = file.name;
      _contentType = extension == 'png' ? 'image/png' : 'image/jpeg';
      _selectedStudy = null;
      _imageUrl = null;
    });
  }

  Future<void> _loadStudies() async {
    final patientId = _patientId;
    if (!mounted || patientId == null) return;
    final requestId = ++_historyRequestId;
    setState(() {
      _loading = true;
      _error = null;
      _selectedStudy = null;
      _imageUrl = null;
    });
    try {
      final result = await widget.api.get(
        'xray-screening/studies',
        token: widget.token,
        query: {'patient_id': patientId},
      );
      final studies = (result as List)
          .map((item) => Map<String, dynamic>.from(item as Map))
          .toList(growable: false);
      if (!mounted ||
          requestId != _historyRequestId ||
          patientId != _patientId) {
        return;
      }
      setState(() => _studies = studies);
    } on ApiException catch (error) {
      if (mounted && requestId == _historyRequestId) {
        setState(() => _error = error.message);
      }
    } finally {
      if (mounted && requestId == _historyRequestId) {
        setState(() => _loading = false);
      }
    }
  }

  Future<void> _upload() async {
    final bytes = _imageBytes;
    final filename = _filename;
    final contentType = _contentType;
    final patientId = _patientId;
    if (bytes == null || filename == null || contentType == null) {
      setState(() => _error = 'Select a JPEG or PNG chest X-ray first.');
      return;
    }
    if (patientId == null) {
      setState(() => _error = 'Select an accepted patient connection first.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await widget.api.postMultipart(
        path: 'xray-screening/studies',
        token: widget.token,
        bytes: bytes,
        filename: filename,
        contentType: contentType,
        fields: {'patient_id': patientId},
      );
      final study = Map<String, dynamic>.from(result as Map);
      if (!mounted) return;
      setState(() {
        _selectedStudy = study;
        _imageUrl = null;
        _imageBytes = null;
        _filename = null;
        _contentType = null;
        _studies = [study, ..._studies];
        _findingsController.text = _flaggedLabels(study).join(', ');
        _interpretationController.clear();
        _commentsController.clear();
      });
      await _loadImageLink(study['id'] as String);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _selectStudy(Map<String, dynamic> study) async {
    setState(() {
      _selectedStudy = study;
      _imageUrl = null;
      _findingsController.text = _flaggedLabels(study).join(', ');
      _interpretationController.text =
          study['radiologist_interpretation'] as String? ?? '';
      _commentsController.text = study['radiologist_comments'] as String? ?? '';
    });
    await _loadImageLink(study['id'] as String);
  }

  Future<void> _loadImageLink(String studyId) async {
    final requestId = ++_imageLinkRequestId;
    try {
      final result = await widget.api.post(
        'xray-screening/studies/$studyId/image-link',
        token: widget.token,
      );
      if (mounted &&
          requestId == _imageLinkRequestId &&
          _selectedStudy?['id'] == studyId) {
        setState(() => _imageUrl = (result as Map)['url'] as String?);
      }
    } on ApiException catch (error) {
      if (mounted &&
          requestId == _imageLinkRequestId &&
          _selectedStudy?['id'] == studyId) {
        setState(() => _error = error.message);
      }
    }
  }

  Future<void> _saveReview() async {
    final study = _selectedStudy;
    if (study == null) return;
    final interpretation = _interpretationController.text.trim();
    if (interpretation.isEmpty) {
      setState(
        () => _error = 'Enter your independent radiologist interpretation.',
      );
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await widget.api.post(
        'xray-screening/studies/${study['id']}/review',
        token: widget.token,
        body: {
          'verified_findings': _findingsController.text
              .split(',')
              .map((finding) => finding.trim())
              .where((finding) => finding.isNotEmpty)
              .toList(),
          'interpretation': interpretation,
          'comments': _commentsController.text.trim().isEmpty
              ? null
              : _commentsController.text.trim(),
        },
      );
      final reviewed = Map<String, dynamic>.from(result as Map);
      if (!mounted) return;
      setState(() {
        _selectedStudy = reviewed;
        _studies = _studies
            .map((item) => item['id'] == reviewed['id'] ? reviewed : item)
            .toList(growable: false);
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  List<String> _flaggedLabels(Map<String, dynamic> study) {
    final outputs = study['model_outputs'];
    if (outputs is! List) return [];
    return outputs
        .whereType<Map>()
        .where((output) => output['flagged'] == true)
        .map((output) => output['label'].toString())
        .toList(growable: false);
  }

  @override
  Widget build(BuildContext context) {
    final connections = _acceptedConnections;
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        const Card(
          color: Color(0xFFFFF4D6),
          child: Padding(
            padding: EdgeInsets.all(14),
            child: Text(
              'Experimental research-only screening. This model is not for '
              'medical use and does not provide a diagnosis. Review the '
              'original image; a qualified radiologist must make the final '
              'interpretation. Do not use this feature for patient-care decisions.',
            ),
          ),
        ),
        if (_error != null) ...[
          const SizedBox(height: 8),
          Text(
            _error!,
            style: TextStyle(color: Theme.of(context).colorScheme.error),
          ),
        ],
        const SizedBox(height: 8),
        if (connections.isEmpty)
          const Card(
            child: Padding(
              padding: EdgeInsets.all(16),
              child: Text(
                'An accepted patient connection is required to use this feature.',
              ),
            ),
          )
        else ...[
          DropdownButtonFormField<String>(
            initialValue: _patientId,
            decoration: const InputDecoration(labelText: 'Connected patient'),
            items: connections
                .map(
                  (connection) => DropdownMenuItem(
                    value: connection['patient_id'] as String,
                    child: Text(
                      connection['patient_name'] as String? ?? 'Patient',
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                )
                .toList(growable: false),
            onChanged: _busy
                ? null
                : (value) {
                    setState(() => _patientId = value);
                    _loadStudies();
                  },
          ),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            onPressed: _busy ? null : _pickImage,
            icon: const Icon(Icons.upload_file),
            label: Text(_filename ?? 'Choose chest X-ray (JPEG/PNG)'),
          ),
          if (_imageBytes != null) ...[
            const SizedBox(height: 8),
            ClipRRect(
              borderRadius: BorderRadius.circular(12),
              child: Image.memory(
                _imageBytes!,
                height: 240,
                fit: BoxFit.contain,
              ),
            ),
            const SizedBox(height: 8),
            FilledButton.icon(
              onPressed: _busy ? null : _upload,
              icon: const Icon(Icons.science_outlined),
              label: Text(
                _busy ? 'Analyzing…' : 'Upload and run experimental analysis',
              ),
            ),
          ],
          const SizedBox(height: 18),
          Row(
            children: [
              Expanded(
                child: Text(
                  'Previous analyses',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
              ),
              IconButton(
                tooltip: 'Refresh history',
                onPressed: _loading ? null : _loadStudies,
                icon: const Icon(Icons.refresh),
              ),
            ],
          ),
          if (_loading) const LinearProgressIndicator(),
          if (!_loading && _studies.isEmpty)
            const Text('No screening studies for this patient.'),
          for (final study in _studies)
            Card(
              child: ListTile(
                title: Text(
                  study['status'] as String? ?? 'Analysis status unavailable',
                ),
                subtitle: Text(
                  DateTime.tryParse(study['created_at'] as String? ?? '')
                          ?.toLocal()
                          .toString() ??
                      '',
                ),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => _selectStudy(study),
              ),
            ),
          if (_selectedStudy != null) ...[
            const SizedBox(height: 12),
            _buildResult(context, _selectedStudy!),
          ],
        ],
      ],
    );
  }

  Widget _buildResult(BuildContext context, Map<String, dynamic> study) {
    final outputs = study['model_outputs'] is List
        ? (study['model_outputs'] as List).whereType<Map>().toList(
            growable: false,
          )
        : const <Map>[];
    final flagged = outputs
        .where((output) => output['flagged'] == true)
        .toList();
    final reviewed = study['review_status'] == 'Reviewed by Radiologist';
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Status: ${study['status']}',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            Text(
              'AI: ${study['analysis_status']} • Review: ${study['review_status']}',
            ),
            Text(
              'Patient: ${_patientDisplayName(study['patient_id'] as String)}',
            ),
            Text(
              'Analyzed: ${DateTime.tryParse(study['analyzed_at'] as String? ?? '')?.toLocal().toString() ?? 'Time unavailable'}',
            ),
            const SizedBox(height: 12),
            if (_imageUrl != null)
              ClipRRect(
                borderRadius: BorderRadius.circular(12),
                child: Image.network(
                  _imageUrl!,
                  height: 260,
                  width: double.infinity,
                  fit: BoxFit.contain,
                  errorBuilder: (context, error, stackTrace) =>
                      const Text('The original image could not be loaded.'),
                ),
              )
            else
              const Text('Loading the private original image…'),
            if (study['quality_warning'] is String)
              _warningCard(study['quality_warning'] as String),
            const SizedBox(height: 10),
            Text(
              'Experimental model outputs — scores are not probabilities '
              'or diagnostic certainty.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            if (study['analysis_status'] == 'AI Analysis Failed')
              const Text(
                'AI analysis failed. Do not rely on model output; the original image still requires radiologist review.',
              )
            else if (flagged.isEmpty)
              const Text(
                'No finding flagged by this AI model. This does not rule out disease. Radiologist review is still required.',
              )
            else ...[
              _warningCard(
                'Potential finding flagged by an experimental AI model. '
                'This is not a confirmed diagnosis. Radiologist verification is required.',
              ),
              for (final output in flagged)
                ListTile(
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  title: Text(output['label'].toString()),
                  subtitle: Text(
                    'Experimental model score: ${output['score']}',
                  ),
                ),
            ],
            if (study['model_name'] is String)
              Text('Model: ${study['model_name']}'),
            ExpansionTile(
              tilePadding: EdgeInsets.zero,
              title: const Text('All supported model outputs'),
              subtitle: const Text(
                'Scores are experimental model outputs only.',
              ),
              children: [
                for (final output in outputs)
                  ListTile(
                    dense: true,
                    contentPadding: EdgeInsets.zero,
                    title: Text(output['label'].toString()),
                    subtitle: Text('Model score: ${output['score']}'),
                    trailing: output['flagged'] == true
                        ? const Icon(Icons.flag_outlined)
                        : null,
                  ),
                const Text(
                  'A score without a flag is not evidence that the finding is absent.',
                ),
              ],
            ),
            if (reviewed) ...[
              const Divider(height: 24),
              Text('Reviewed by Radiologist'),
              if (study['radiologist_interpretation'] is String)
                Text(study['radiologist_interpretation'] as String),
              if (study['radiologist_comments'] is String)
                Text('Comments: ${study['radiologist_comments']}'),
              if (study['final_report_id'] is String)
                Text('Final report reference: ${study['final_report_id']}'),
            ] else if (widget.isRadiologist && !reviewed) ...[
              const Divider(height: 24),
              TextField(
                controller: _findingsController,
                decoration: const InputDecoration(
                  labelText: 'Verified findings (comma-separated)',
                  helperText: 'Confirm, modify, or remove AI-flagged findings.',
                ),
              ),
              TextField(
                controller: _interpretationController,
                minLines: 3,
                maxLines: 8,
                decoration: const InputDecoration(
                  labelText: 'Independent radiologist interpretation',
                ),
              ),
              TextField(
                controller: _commentsController,
                minLines: 2,
                maxLines: 5,
                decoration: const InputDecoration(
                  labelText: 'Comments (optional)',
                ),
              ),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: _busy ? null : _saveReview,
                child: Text(_busy ? 'Saving…' : 'Save verified report'),
              ),
            ] else if (!reviewed) ...[
              const Divider(height: 24),
              const Text('Awaiting Radiologist Review'),
            ],
          ],
        ),
      ),
    );
  }

  Widget _warningCard(String message) => Container(
    width: double.infinity,
    margin: const EdgeInsets.symmetric(vertical: 8),
    padding: const EdgeInsets.all(12),
    decoration: BoxDecoration(
      color: const Color(0xFFFFF4D6),
      borderRadius: BorderRadius.circular(10),
    ),
    child: Text(message),
  );

  String _patientDisplayName(String patientId) {
    final connection = _acceptedConnections.where(
      (item) => item['patient_id'] == patientId,
    );
    if (connection.isEmpty) return patientId;
    final name = connection.first['patient_name'] as String?;
    return name == null || name.trim().isEmpty
        ? patientId
        : '$name ($patientId)';
  }
}
