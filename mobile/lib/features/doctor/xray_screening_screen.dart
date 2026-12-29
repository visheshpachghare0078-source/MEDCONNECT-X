import 'dart:convert';
import 'dart:io';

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
  String? _highlightedB64;
  String? _highlightedRegionB64;
  String? _highlightTargetLabel;
  bool _loadingHighlight = false;
  final _findingsController = TextEditingController();
  final _interpretationController = TextEditingController();
  final _commentsController = TextEditingController();
  bool _loading = false;
  bool _busy = false;
  String? _error;
  int _historyRequestId = 0;
  int _imageLinkRequestId = 0;
  int _highlightRequestId = 0;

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
        type: FileType.image,
        withData: true,
      );
    } on PlatformException {
      if (mounted) setState(() => _error = 'Could not open the image picker.');
      return;
    }
    if (result == null || result.files.isEmpty) return;
    final file = result.files.first;
    var bytes = file.bytes;
    if (bytes == null && file.path != null) {
      try {
        bytes = await File(file.path!).readAsBytes();
      } catch (_) {
        bytes = null;
      }
    }
    if (bytes == null || bytes.isEmpty) {
      setState(() => _error = 'Choose a readable JPEG, PNG, or WEBP image.');
      return;
    }
    final detectedMime = _sniffImageMime(bytes, file.extension);
    if (detectedMime == null) {
      setState(() => _error = 'Unsupported image format. Choose a JPEG, PNG, or WEBP image.');
      return;
    }
    setState(() {
      _imageBytes = bytes;
      _filename = file.name;
      _contentType = detectedMime;
      _selectedStudy = null;
      _imageUrl = null;
    });
  }

  static String? _sniffImageMime(List<int> bytes, String? extension) {
    if (bytes.length >= 3 && bytes[0] == 0xFF && bytes[1] == 0xD8 && bytes[2] == 0xFF) {
      return 'image/jpeg';
    }
    if (bytes.length >= 8 &&
        bytes[0] == 0x89 &&
        bytes[1] == 0x50 &&
        bytes[2] == 0x4E &&
        bytes[3] == 0x47) {
      return 'image/png';
    }
    if (bytes.length >= 12 &&
        bytes[0] == 0x52 &&
        bytes[1] == 0x49 &&
        bytes[2] == 0x46 &&
        bytes[3] == 0x46 &&
        bytes[8] == 0x57 &&
        bytes[9] == 0x45 &&
        bytes[10] == 0x42 &&
        bytes[11] == 0x50) {
      return 'image/webp';
    }
    final ext = extension?.toLowerCase();
    if (ext == 'png') return 'image/png';
    if (ext == 'webp') return 'image/webp';
    if (ext == 'jpg' || ext == 'jpeg') return 'image/jpeg';
    return null;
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
        _highlightedB64 = null;
        _highlightedRegionB64 = null;
        _highlightTargetLabel = null;
        _imageBytes = null;
        _filename = null;
        _contentType = null;
        _studies = [study, ..._studies];
        _findingsController.text = _flaggedLabels(study).join(', ');
        _interpretationController.clear();
        _commentsController.clear();
      });
      await Future.wait([
        _loadImageLink(study['id'] as String),
        _loadHighlight(study),
      ]);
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
      _highlightedB64 = null;
      _highlightedRegionB64 = null;
      _highlightTargetLabel = null;
      _findingsController.text = _flaggedLabels(study).join(', ');
      _interpretationController.text =
          study['radiologist_interpretation'] as String? ?? '';
      _commentsController.text = study['radiologist_comments'] as String? ?? '';
    });
    await Future.wait([
      _loadImageLink(study['id'] as String),
      _loadHighlight(study),
    ]);
  }

  Future<void> _loadHighlight(Map<String, dynamic> study) async {
    final studyId = study['id'] as String;
    if (_flaggedLabels(study).isEmpty) return;
    final requestId = ++_highlightRequestId;
    if (mounted) setState(() => _loadingHighlight = true);
    try {
      final result = await widget.api.get(
        'xray-screening/studies/$studyId/highlight',
        token: widget.token,
      );
      if (mounted &&
          requestId == _highlightRequestId &&
          _selectedStudy?['id'] == studyId) {
        final data = result as Map;
        setState(() {
          _highlightedB64 = data['highlighted_image_base64'] as String?;
          _highlightedRegionB64 =
              data['highlighted_region_image_base64'] as String?;
          _highlightTargetLabel = data['target_label'] as String?;
        });
      }
    } on ApiException {
      // Optional visual aid; keep original image visible even if unavailable.
    } finally {
      if (mounted &&
          requestId == _highlightRequestId &&
          _selectedStudy?['id'] == studyId) {
        setState(() => _loadingHighlight = false);
      }
    }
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

  static const Map<String, String> _plainMeanings = {
    'Atelectasis': 'Part of the lung looks less full of air than usual.',
    'Consolidation': 'An area of the lung looks fuller or thicker than normal air.',
    'Infiltration': 'A small area in the lung looks cloudy on the picture.',
    'Pneumothorax': 'There may be air trapped outside the lung in the chest.',
    'Edema': 'There may be extra fluid inside the lungs.',
    'Emphysema': 'The tiny air sacs in the lung may be stretched or worn.',
    'Fibrosis': 'Some lung tissue may look scarred or stiff.',
    'Effusion': 'There may be extra fluid sitting around the lung.',
    'Pneumonia': 'Signs that can sometimes happen with a lung infection.',
    'Pleural Thickening': 'The thin outer lining around the lung looks thicker than usual.',
    'Cardiomegaly': 'The heart shadow looks bigger than usual on the X-ray.',
    'Nodule': 'A small round spot shows up in the lung area.',
    'Mass': 'A larger spot shows up in the lung area.',
    'Hernia': 'Part of the stomach area may be pushing up near the chest.',
    'Lung Lesion': 'An unusual spot appears in the lung area.',
    'Fracture': 'A rib or bone in the picture may look cracked or broken.',
    'Lung Opacity': 'A hazy or cloudy patch shows up on the lung picture.',
    'Enlarged Cardiomediastinum':
        'The middle area of the chest around the heart looks wider than usual.',
  };

  static String _humanLabel(String raw) => raw.replaceAll('_', ' ').trim();

  static String _formatScore(Object? raw) {
    final value = raw is num ? raw.toDouble() : double.tryParse('$raw');
    if (value == null) return '—';
    return value.toStringAsFixed(2);
  }

  static double _scoreValue(Object? raw) {
    final value = raw is num ? raw.toDouble() : double.tryParse('$raw');
    if (value == null) return 0;
    return value.clamp(0.0, 1.0);
  }

  String _formatDateTime(BuildContext context, String? raw) {
    final parsed = DateTime.tryParse(raw ?? '')?.toLocal();
    if (parsed == null) return 'Time unavailable';
    final loc = MaterialLocalizations.of(context);
    final date = loc.formatMediumDate(parsed);
    final time = loc.formatTimeOfDay(TimeOfDay.fromDateTime(parsed));
    return '$date · $time';
  }

  List<Map> _dedupedSortedOutputs(Map<String, dynamic> study) {
    final rawOutputs = study['model_outputs'];
    if (rawOutputs is! List) return const <Map>[];
    final byLabel = <String, Map>{};
    for (final item in rawOutputs.whereType<Map>()) {
      final label = _humanLabel(item['label'].toString());
      final existing = byLabel[label];
      if (existing == null ||
          _scoreValue(item['score']) > _scoreValue(existing['score'])) {
        byLabel[label] = item;
      }
    }
    final list = byLabel.values.toList();
    list.sort(
      (a, b) => _scoreValue(b['score']).compareTo(_scoreValue(a['score'])),
    );
    return list;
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
        _warningCard(
          context,
          'Experimental research-only screening. This model is not for '
          'medical use and does not provide a diagnosis. Review the '
          'original image; a qualified radiologist must make the final '
          'interpretation. Do not use this feature for patient-care decisions.',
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
                  _formatDateTime(context, study['created_at'] as String?),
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
    final outputs = _dedupedSortedOutputs(study);
    final flagged = outputs
        .where((output) => output['flagged'] == true)
        .toList();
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
            const SizedBox(height: 6),
            Text(
              'Patient: ${_patientDisplayName(study['patient_id'] as String)}',
              style: Theme.of(context).textTheme.bodyMedium,
            ),
            Text(
              'Analyzed: ${_formatDateTime(context, study['analyzed_at'] as String?)}',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: 6),
            Wrap(
              spacing: 8,
              runSpacing: 6,
              children: [
                Chip(
                  visualDensity: VisualDensity.compact,
                  avatar: const Icon(Icons.auto_awesome, size: 14),
                  label: Text(
                    study['analysis_status'] as String? ?? 'Analysis status',
                    style: const TextStyle(fontSize: 12),
                  ),
                ),
                Chip(
                  visualDensity: VisualDensity.compact,
                  avatar: Icon(
                    reviewed ? Icons.verified_outlined : Icons.schedule,
                    size: 14,
                  ),
                  label: Text(
                    study['review_status'] as String? ?? 'Review status',
                    style: const TextStyle(fontSize: 12),
                  ),
                ),
              ],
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
            if (flagged.isNotEmpty && _loadingHighlight)
              const Padding(
                padding: EdgeInsets.only(top: 12),
                child: Row(
                  children: [
                    SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    ),
                    SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Generating experimental Grad-CAM highlight & arrow…',
                        style: TextStyle(fontSize: 12),
                      ),
                    ),
                  ],
                ),
              ),
            if (_highlightedB64 != null && _highlightedB64!.isNotEmpty) ...[
              const SizedBox(height: 12),
              Text(
                _highlightTargetLabel != null && _highlightTargetLabel!.isNotEmpty
                    ? 'AI Highlight with Arrow · ${_humanLabel(_highlightTargetLabel!)} (Experimental)'
                    : 'AI Highlight with Arrow (Experimental)',
                style: Theme.of(context).textTheme.titleSmall?.copyWith(
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 4),
              const Text(
                'Arrow marks peak experimental model attention — not a confirmed diagnosis. Radiologist verification required.',
                style: TextStyle(fontSize: 11),
              ),
              const SizedBox(height: 6),
              ClipRRect(
                borderRadius: BorderRadius.circular(12),
                child: Image.memory(
                  base64Decode(_highlightedB64!),
                  height: 260,
                  width: double.infinity,
                  fit: BoxFit.contain,
                ),
              ),
            ],
            if (_highlightedRegionB64 != null &&
                _highlightedRegionB64!.isNotEmpty) ...[
              const SizedBox(height: 12),
              Text(
                'Zoomed Highlighted Region with Arrow (Experimental)',
                style: Theme.of(context).textTheme.titleSmall?.copyWith(
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 6),
              ClipRRect(
                borderRadius: BorderRadius.circular(12),
                child: Image.memory(
                  base64Decode(_highlightedRegionB64!),
                  height: 200,
                  width: double.infinity,
                  fit: BoxFit.contain,
                ),
              ),
            ],
            if (study['quality_warning'] is String)
              _warningCard(context, study['quality_warning'] as String),
            const SizedBox(height: 12),
            _infoCard(
              context,
              study['analysis_status'] == 'AI Analysis Failed'
                  ? 'In simple words: The computer check could not finish reading this picture. A specialist doctor still needs to look at the X-ray.'
                  : flagged.isEmpty
                  ? 'In simple words: The computer check did not mark any area for a closer look. This does not mean everything is definitely fine — a specialist doctor still needs to check the X-ray.'
                  : 'In simple words: The computer check marked ${flagged.length} area${flagged.length == 1 ? '' : 's'} for a doctor to look at more closely (${flagged.map((o) => _humanLabel(o['label'].toString())).join(', ')}). This is NOT a diagnosis — only a doctor can confirm what the X-ray shows.',
              flagged.isEmpty ? normalColor : flagColor,
              flagged.isEmpty
                  ? Icons.check_circle_outline
                  : Icons.lightbulb_outline,
            ),
            const SizedBox(height: 8),
            Text(
              'What the computer saw',
              style: Theme.of(context).textTheme.titleSmall?.copyWith(
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 4),
            Text(
              'Each item has a score from 0.00 to 1.00. Items at 0.50 or higher '
              'are marked for a doctor to check. Scores are experimental model '
              'outputs — not probabilities or a diagnosis.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            if (study['analysis_status'] == 'AI Analysis Failed')
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Text(
                  'AI analysis failed. Do not rely on model output; the original image still requires radiologist review.',
                  style: TextStyle(color: Theme.of(context).colorScheme.error),
                ),
              )
            else if (flagged.isEmpty)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: _infoCard(
                  context,
                  'No findings flagged by this AI model. This does not rule out disease — radiologist review is still required.',
                  normalColor,
                  Icons.check_circle_outline,
                ),
              )
            else ...[
              const SizedBox(height: 8),
              for (final output in flagged)
                _findingCard(
                  context,
                  output,
                  accentColor: flagColor,
                  isFlagged: true,
                ),
            ],
            const SizedBox(height: 8),
            _infoCard(
              context,
              reviewed
                  ? 'Next step: A specialist doctor has already reviewed this X-ray. Check the doctor’s note below.'
                  : 'Next step: Wait for a qualified radiologist to review the original X-ray picture and write the final report. Do not worry based on the computer score alone.',
              normalColor,
              reviewed ? Icons.verified_outlined : Icons.medical_information_outlined,
            ),
            const SizedBox(height: 4),
            ExpansionTile(
              tilePadding: EdgeInsets.zero,
              title: Text('See all ${outputs.length} checked items'),
              subtitle: const Text(
                'Ordered from highest score to lowest.',
              ),
              children: [
                for (final output in outputs)
                  _findingCard(
                    context,
                    output,
                    accentColor: output['flagged'] == true
                        ? flagColor
                        : normalColor,
                    isFlagged: output['flagged'] == true,
                  ),
                const SizedBox(height: 4),
                Text(
                  'A score without a flag is not evidence that the finding is absent.',
                  style: Theme.of(context).textTheme.bodySmall,
                ),
                if (study['model_name'] is String) ...[
                  const SizedBox(height: 6),
                  Text(
                    'Model: ${study['model_name']}',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
                const SizedBox(height: 8),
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

  Widget _findingCard(
    BuildContext context,
    Map output, {
    required Color accentColor,
    required bool isFlagged,
  }) {
    final label = _humanLabel(output['label'].toString());
    final meaning = _plainMeanings[label];
    final score = _scoreValue(output['score']);
    final scoreText = _formatScore(output['score']);
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: accentColor.withValues(alpha: isFlagged ? 0.14 : 0.06),
        borderRadius: BorderRadius.circular(10),
        border: Border.all(
          color: accentColor.withValues(alpha: isFlagged ? 0.65 : 0.25),
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  label,
                  style: const TextStyle(
                    fontWeight: FontWeight.w700,
                    fontSize: 14,
                  ),
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                decoration: BoxDecoration(
                  color: accentColor.withValues(alpha: 0.2),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Text(
                  isFlagged
                      ? 'Needs doctor look · $scoreText'
                      : 'Lower score · $scoreText',
                  style: TextStyle(
                    fontSize: 11.5,
                    fontWeight: FontWeight.w700,
                    color: accentColor,
                  ),
                ),
              ),
            ],
          ),
          if (meaning != null) ...[
            const SizedBox(height: 4),
            Text(
              meaning,
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
          const SizedBox(height: 8),
          ClipRRect(
            borderRadius: BorderRadius.circular(4),
            child: LinearProgressIndicator(
              value: score,
              minHeight: 5,
              backgroundColor: accentColor.withValues(alpha: 0.15),
              valueColor: AlwaysStoppedAnimation<Color>(accentColor),
            ),
          ),
        ],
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
    margin: const EdgeInsets.symmetric(vertical: 8),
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

  String _patientDisplayName(String patientId) {
    final connection = _acceptedConnections.where(
      (item) => item['patient_id'] == patientId,
    );
    if (connection.isEmpty) return 'Patient';
    final name = connection.first['patient_name'] as String?;
    return name == null || name.trim().isEmpty ? 'Patient' : name.trim();
  }
}
