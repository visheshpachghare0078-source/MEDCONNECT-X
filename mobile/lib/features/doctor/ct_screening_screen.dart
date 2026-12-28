import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../services/medconnect_api.dart';

class CtScreeningScreen extends StatefulWidget {
  const CtScreeningScreen({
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
  State<CtScreeningScreen> createState() => _CtScreeningScreenState();
}

class _CtScreeningScreenState extends State<CtScreeningScreen> {
  static const List<String> _bodyRegions = [
    'chest',
    'head',
    'abdomen',
    'pelvis',
    'spine',
    'other',
  ];

  String? _patientId;
  String _bodyRegion = 'chest';
  Uint8List? _fileBytes;
  String? _filename;
  String? _contentType;
  List<Map<String, dynamic>> _studies = [];
  Map<String, dynamic>? _selectedStudy;
  String? _imageUrl;
  bool _loading = false;
  bool _busy = false;
  String? _error;
  int _loadEpoch = 0;

  final _findingsController = TextEditingController();
  final _interpretationController = TextEditingController();
  final _commentsController = TextEditingController();

  List<Map<String, dynamic>> get _acceptedConnections => widget.connections
      .where((connection) => connection['status'] == 'accepted')
      .toList(growable: false);

  @override
  void initState() {
    super.initState();
    final connections = _acceptedConnections;
    if (connections.isNotEmpty) {
      _patientId = connections.first['patient_id'] as String?;
      WidgetsBinding.instance.addPostFrameCallback((_) => _loadStudies());
    }
  }

  @override
  void didUpdateWidget(covariant CtScreeningScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    final validIds = _acceptedConnections
        .map((c) => c['patient_id'] as String)
        .toSet();
    if (!validIds.contains(_patientId)) {
      _patientId = validIds.isEmpty ? null : validIds.first;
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

  Future<void> _loadStudies() async {
    final patientId = _patientId;
    if (patientId == null) return;
    final epoch = ++_loadEpoch;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final result = await widget.api.get(
        'ct-screening/studies',
        token: widget.token,
        query: {'patient_id': patientId},
      );
      if (!mounted || epoch != _loadEpoch) return;
      final studies = (result as List)
          .whereType<Map>()
          .map((item) => Map<String, dynamic>.from(item))
          .toList(growable: false);
      setState(() {
        _studies = studies;
        if (_selectedStudy != null) {
          final selectedId = _selectedStudy!['id'];
          _selectedStudy = studies.cast<Map<String, dynamic>?>().firstWhere(
                (item) => item?['id'] == selectedId,
                orElse: () => null,
              );
        }
      });
    } on ApiException catch (error) {
      if (mounted && epoch == _loadEpoch) setState(() => _error = error.message);
    } catch (_) {
      if (mounted && epoch == _loadEpoch) {
        setState(() => _error = 'Unable to load CT studies.');
      }
    } finally {
      if (mounted && epoch == _loadEpoch) setState(() => _loading = false);
    }
  }

  Future<void> _pickFile() async {
    setState(() => _error = null);
    try {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.custom,
        allowedExtensions: ['nii', 'gz', 'jpg', 'jpeg', 'png'],
        withData: true,
      );
      if (result == null || result.files.isEmpty) return;
      final file = result.files.first;
      final bytes = file.bytes;
      if (bytes == null || bytes.isEmpty) {
        setState(() => _error = 'Could not read the selected CT file.');
        return;
      }
      final lower = file.name.toLowerCase();
      final mime = lower.endsWith('.nii.gz')
          ? 'application/gzip'
          : lower.endsWith('.nii')
          ? 'application/octet-stream'
          : lower.endsWith('.png')
          ? 'image/png'
          : 'image/jpeg';
      setState(() {
        _fileBytes = bytes;
        _filename = file.name;
        _contentType = mime;
      });
    } catch (error) {
      if (mounted) setState(() => _error = 'Could not pick file: $error');
    }
  }

  Future<void> _upload() async {
    final patientId = _patientId;
    final bytes = _fileBytes;
    final filename = _filename;
    if (patientId == null || bytes == null || filename == null) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await widget.api.postMultipart(
        path: 'ct-screening/studies',
        token: widget.token,
        bytes: bytes,
        filename: filename,
        contentType: _contentType ?? 'application/octet-stream',
        fields: {'patient_id': patientId, 'body_region': _bodyRegion},
      );
      if (!mounted) return;
      final study = Map<String, dynamic>.from(result as Map);
      setState(() {
        _studies = [study, ..._studies];
        _selectedStudy = study;
        _imageUrl = null;
        _fileBytes = null;
        _filename = null;
      });
      await _loadImageLinkIf2D(study);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to upload CT study.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _saveReview(Map<String, dynamic> study) async {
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
        'ct-screening/studies/${study['id']}/review',
        token: widget.token,
        body: {
          'verified_findings': _findingsController.text
              .split(',')
              .map((f) => f.trim())
              .where((f) => f.isNotEmpty)
              .toList(),
          'interpretation': interpretation,
          'comments': _commentsController.text.trim().isEmpty
              ? null
              : _commentsController.text.trim(),
        },
      );
      if (!mounted) return;
      final reviewed = Map<String, dynamic>.from(result as Map);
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

  Future<void> _selectStudy(Map<String, dynamic> study) async {
    setState(() {
      _selectedStudy = study;
      _imageUrl = null;
    });
    await _loadImageLinkIf2D(study);
  }

  Future<void> _loadImageLinkIf2D(Map<String, dynamic> study) async {
    final ct = (study['content_type'] as String? ?? '').toLowerCase();
    if (ct != 'image/jpeg' && ct != 'image/png') return;
    try {
      final res = await widget.api.post(
        'ct-screening/studies/${study['id']}/file-link',
        token: widget.token,
      );
      if (!mounted || _selectedStudy?['id'] != study['id']) return;
      if (res is Map && res['url'] is String) {
        setState(() => _imageUrl = res['url'] as String);
      }
    } catch (_) {
      // Non-fatal: metadata and radiologist review still work.
    }
  }

  String _formatDateTime(BuildContext context, String? raw) {
    final parsed = DateTime.tryParse(raw ?? '')?.toLocal();
    if (parsed == null) return 'Time unavailable';
    final loc = MaterialLocalizations.of(context);
    return '${loc.formatMediumDate(parsed)} · ${loc.formatTimeOfDay(TimeOfDay.fromDateTime(parsed))}';
  }

  String _humanLabel(String raw) => raw.replaceAll('_', ' ').trim();

  double _scoreValue(Object? raw) {
    final value = raw is num ? raw.toDouble() : double.tryParse('$raw');
    if (value == null) return 0;
    return value.clamp(0.0, 1.0);
  }

  String _formatScore(Object? raw) {
    final value = raw is num ? raw.toDouble() : double.tryParse('$raw');
    return value == null ? '—' : value.toStringAsFixed(2);
  }

  String _patientDisplayName(String patientId) {
    final match = _acceptedConnections.where(
      (item) => item['patient_id'] == patientId,
    );
    if (match.isEmpty) return 'Patient';
    final name = match.first['patient_name'] as String?;
    return name == null || name.trim().isEmpty ? 'Patient' : name.trim();
  }

  @override
  Widget build(BuildContext context) {
    final connections = _acceptedConnections;
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        _warningCard(
          context,
          'Experimental research-only CT screening (MONAI). Not for medical use '
          'and does not provide a diagnosis. 3D AI analysis requires a NIfTI '
          '(.nii/.nii.gz) volume and a licensed MONAI bundle; 2D JPEG/PNG key '
          'slices are saved for radiologist review only.',
          icon: Icons.warning_amber_rounded,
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
                'An accepted patient connection is required to use CT screening.',
              ),
            ),
          )
        else ...[
          DropdownButtonFormField<String>(
            initialValue: _patientId,
            decoration: const InputDecoration(labelText: 'Connected patient'),
            items: connections
                .map(
                  (c) => DropdownMenuItem(
                    value: c['patient_id'] as String,
                    child: Text(c['patient_name'] as String? ?? 'Patient'),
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
          const SizedBox(height: 10),
          DropdownButtonFormField<String>(
            initialValue: _bodyRegion,
            decoration: const InputDecoration(labelText: 'CT body region'),
            items: _bodyRegions
                .map(
                  (region) => DropdownMenuItem(
                    value: region,
                    child: Text(region[0].toUpperCase() + region.substring(1)),
                  ),
                )
                .toList(growable: false),
            onChanged: _busy
                ? null
                : (value) {
                    if (value != null) setState(() => _bodyRegion = value);
                  },
          ),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            onPressed: _busy ? null : _pickFile,
            icon: const Icon(Icons.upload_file),
            label: Text(
              _filename ?? 'Choose CT file (.nii, .nii.gz, JPEG, PNG)',
              overflow: TextOverflow.ellipsis,
            ),
          ),
          if (_fileBytes != null) ...[
            if (_contentType == 'image/jpeg' || _contentType == 'image/png') ...[
              const SizedBox(height: 8),
              ClipRRect(
                borderRadius: BorderRadius.circular(12),
                child: Image.memory(_fileBytes!, height: 220, fit: BoxFit.contain),
              ),
            ],
            const SizedBox(height: 8),
            FilledButton.icon(
              onPressed: _busy ? null : _upload,
              icon: const Icon(Icons.science_outlined),
              label: Text(
                _busy ? 'Uploading & analyzing…' : 'Upload CT study',
              ),
            ),
          ],
          const SizedBox(height: 18),
          Row(
            children: [
              Expanded(
                child: Text(
                  'Previous CT studies',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
              ),
              IconButton(
                tooltip: 'Refresh CT history',
                onPressed: _loading ? null : _loadStudies,
                icon: const Icon(Icons.refresh),
              ),
            ],
          ),
          if (_loading) const LinearProgressIndicator(),
          if (!_loading && _studies.isEmpty)
            const Text('No CT screening studies for this patient.'),
          for (final study in _studies)
            Card(
              child: ListTile(
                title: Text(
                  '${study['filename'] ?? 'CT Study'} · ${(study['body_region'] ?? 'chest').toString().toUpperCase()}',
                ),
                subtitle: Text(
                  '${study['status']} · ${_formatDateTime(context, study['created_at'] as String?)}',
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
        ? (study['model_outputs'] as List).whereType<Map>().toList()
        : <Map>[];
    outputs.sort(
      (a, b) => _scoreValue(b['score']).compareTo(_scoreValue(a['score'])),
    );
    final flagged = outputs.where((o) => o['flagged'] == true).toList();
    final reviewed = study['review_status'] == 'Reviewed by Radiologist';
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final flagColor = isDark ? Colors.orange.shade300 : Colors.orange.shade800;
    final normalColor = isDark ? Colors.teal.shade200 : Colors.teal.shade700;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              study['status'] as String? ?? 'Awaiting Radiologist Review',
              style: Theme.of(context).textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 4),
            Text('Patient: ${_patientDisplayName(study['patient_id'] as String)}'),
            Text(
              'Region: ${(study['body_region'] ?? 'chest').toString().toUpperCase()} · '
              '${_formatDateTime(context, study['analyzed_at'] as String?)}',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            if (study['quality_warning'] is String)
              _warningCard(context, study['quality_warning'] as String),
            if (_imageUrl != null) ...[
              const SizedBox(height: 8),
              ClipRRect(
                borderRadius: BorderRadius.circular(12),
                child: Image.network(
                  _imageUrl!,
                  height: 240,
                  width: double.infinity,
                  fit: BoxFit.contain,
                  errorBuilder: (context, error, stackTrace) =>
                      const Text('The CT image preview could not be loaded.'),
                ),
              ),
            ],
            const SizedBox(height: 8),
            _infoCard(
              context,
              study['analysis_status'] == '2D Slice (No 3D AI)'
                  ? 'In simple words: This 2D CT image is saved safely for a specialist doctor to review. Automatic 3D AI screening only runs on full .nii / .nii.gz CT volumes.'
                  : study['analysis_status'] == 'AI Analysis Failed'
                  ? 'In simple words: The computer CT check could not run (no fake score is shown). A specialist doctor must review the scan directly.'
                  : flagged.isEmpty
                  ? 'In simple words: The computer check did not mark any area for a closer look. A specialist doctor still needs to confirm the CT scan.'
                  : 'In simple words: The computer check marked ${flagged.length} area${flagged.length == 1 ? '' : 's'} for a doctor to look at more closely. This is NOT a diagnosis.',
              flagged.isEmpty ? normalColor : flagColor,
              flagged.isEmpty
                  ? Icons.check_circle_outline
                  : Icons.lightbulb_outline,
            ),
            if (outputs.isNotEmpty) ...[
              const SizedBox(height: 8),
              for (final output in outputs)
                Container(
                  width: double.infinity,
                  margin: const EdgeInsets.only(bottom: 8),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: (output['flagged'] == true ? flagColor : normalColor)
                        .withValues(alpha: 0.12),
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(
                      color: (output['flagged'] == true ? flagColor : normalColor)
                          .withValues(alpha: 0.45),
                    ),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              _humanLabel(output['label'].toString()),
                              style: const TextStyle(fontWeight: FontWeight.bold),
                            ),
                          ),
                          Text(
                            output['flagged'] == true
                                ? 'Needs doctor look · ${_formatScore(output['score'])}'
                                : 'Lower score · ${_formatScore(output['score'])}',
                            style: TextStyle(
                              fontSize: 11.5,
                              fontWeight: FontWeight.w700,
                              color: output['flagged'] == true
                                  ? flagColor
                                  : normalColor,
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      LinearProgressIndicator(
                        value: _scoreValue(output['score']),
                        minHeight: 5,
                      ),
                    ],
                  ),
                ),
            ],
            if (reviewed) ...[
              const Divider(height: 24),
              const Text(
                'Reviewed by Radiologist',
                style: TextStyle(fontWeight: FontWeight.bold),
              ),
              if (study['radiologist_interpretation'] is String)
                Text(study['radiologist_interpretation'] as String),
              if (study['radiologist_comments'] is String)
                Text('Comments: ${study['radiologist_comments']}'),
              if (study['final_report_id'] is String)
                Text('Final report reference: ${study['final_report_id']}'),
            ] else if (widget.isRadiologist) ...[
              const Divider(height: 24),
              TextField(
                controller: _findingsController,
                decoration: const InputDecoration(
                  labelText: 'Verified findings (comma-separated)',
                ),
              ),
              TextField(
                controller: _interpretationController,
                minLines: 3,
                maxLines: 6,
                decoration: const InputDecoration(
                  labelText: 'Independent radiologist interpretation',
                ),
              ),
              TextField(
                controller: _commentsController,
                minLines: 2,
                maxLines: 4,
                decoration: const InputDecoration(
                  labelText: 'Comments (optional)',
                ),
              ),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: _busy ? null : () => _saveReview(study),
                child: Text(_busy ? 'Saving…' : 'Save verified CT report'),
              ),
            ] else ...[
              const Divider(height: 24),
              const Text('Awaiting Radiologist Review'),
            ],
          ],
        ),
      ),
    );
  }

  Widget _infoCard(
    BuildContext context,
    String message,
    Color color,
    IconData icon,
  ) => Container(
    width: double.infinity,
    margin: const EdgeInsets.symmetric(vertical: 6),
    padding: const EdgeInsets.all(12),
    decoration: BoxDecoration(
      color: color.withValues(alpha: 0.12),
      borderRadius: BorderRadius.circular(10),
      border: Border.all(color: color.withValues(alpha: 0.45)),
    ),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(icon, color: color, size: 18),
        const SizedBox(width: 8),
        Expanded(child: Text(message, style: const TextStyle(fontSize: 13))),
      ],
    ),
  );

  Widget _warningCard(
    BuildContext context,
    String message, {
    IconData icon = Icons.info_outline,
  }) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final bg = isDark ? const Color(0xFF3A2D12) : const Color(0xFFFFF4D6);
    final fg = isDark ? const Color(0xFFFFE6A7) : const Color(0xFF3D2E05);
    final border = isDark ? const Color(0xFF9C7824) : const Color(0xFFE6C667);
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.symmetric(vertical: 8),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: border),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: fg, size: 18),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              message,
              style: TextStyle(color: fg, fontSize: 13, height: 1.35),
            ),
          ),
        ],
      ),
    );
  }
}
