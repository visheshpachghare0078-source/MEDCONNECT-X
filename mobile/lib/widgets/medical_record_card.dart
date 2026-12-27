import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../services/medconnect_api.dart';
import 'shared_widgets.dart';

class MedicalRecordCard extends StatefulWidget {
  const MedicalRecordCard({
    required this.record,
    required this.api,
    required this.token,
    this.allowUpload = false,
    super.key,
  });

  final Map<String, dynamic> record;
  final MedConnectApi api;
  final String token;
  final bool allowUpload;

  @override
  State<MedicalRecordCard> createState() => MedicalRecordCardState();
}

class MedicalRecordCardState extends State<MedicalRecordCard> {
  List<Map<String, dynamic>> _documents = [];
  bool _showDocuments = false;
  bool _loadedDocuments = false;
  bool _loadingDocuments = false;
  bool _uploading = false;
  bool _analyzingReport = false;
  String? _documentError;
  String? _openingDocumentId;

  String get _documentsPath =>
      'medical-records/${Uri.encodeComponent(widget.record['id'] as String)}/documents';

  Future<void> _loadDocuments() async {
    if (_loadingDocuments) return;
    setState(() {
      _loadingDocuments = true;
      _documentError = null;
    });
    try {
      final result = await widget.api.get(_documentsPath, token: widget.token);
      if (!mounted) return;
      setState(() {
        _documents = (result as List)
            .map((item) => Map<String, dynamic>.from(item as Map))
            .toList();
        _loadedDocuments = true;
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _documentError = error.message);
    } catch (_) {
      if (mounted) {
        setState(() => _documentError = 'Unable to load attachments.');
      }
    } finally {
      if (mounted) setState(() => _loadingDocuments = false);
    }
  }

  Future<void> _toggleDocuments() async {
    final show = !_showDocuments;
    setState(() => _showDocuments = show);
    if (show && !_loadedDocuments) await _loadDocuments();
  }

  Future<void> _uploadDocument() async {
    if (_uploading) return;
    try {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.custom,
        allowedExtensions: const ['pdf', 'jpg', 'jpeg', 'png'],
      );
      if (result == null || !mounted) return;
      final file = result.files.single;
      const maximumBytes = 20 * 1024 * 1024;
      if (file.size > maximumBytes) {
        _showDocumentMessage(
          'Choose a file no larger than 20 MiB.',
          isError: true,
        );
        return;
      }
      setState(() => _uploading = true);
      final bytes = await file.xFile.readAsBytes();
      if (!mounted) return;
      if (bytes.length > maximumBytes) {
        _showDocumentMessage(
          'Choose a file no larger than 20 MiB.',
          isError: true,
        );
        return;
      }
      final extension = file.extension?.toLowerCase() ?? '';
      final contentType = switch (extension) {
        'pdf' => 'application/pdf',
        'jpg' || 'jpeg' => 'image/jpeg',
        'png' => 'image/png',
        _ => null,
      };
      if (contentType == null) {
        _showDocumentMessage('Choose a PDF, JPEG, or PNG file.', isError: true);
        return;
      }
      await widget.api.uploadMedicalDocument(
        medicalRecordId: widget.record['id'] as String,
        token: widget.token,
        bytes: bytes,
        filename: file.name,
        contentType: contentType,
      );
      _loadedDocuments = false;
      if (mounted) {
        _showDocumentMessage('Attachment uploaded securely.');
        await _loadDocuments();
      }
    } on ApiException catch (error) {
      if (mounted) _showDocumentMessage(error.message, isError: true);
    } catch (_) {
      if (mounted) {
        _showDocumentMessage(
          'Unable to upload this attachment.',
          isError: true,
        );
      }
    } finally {
      if (mounted) setState(() => _uploading = false);
    }
  }

  Future<void> _openDocument(Map<String, dynamic> document) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Open secure attachment?'),
        content: const Text(
          'The file opens through a secure link that expires after about one minute.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(dialogContext).pop(true),
            child: const Text('Open'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;

    final documentId = document['id'] as String;
    setState(() => _openingDocumentId = documentId);
    try {
      final response = await widget.api.post(
        '$_documentsPath/$documentId/download-link',
        token: widget.token,
      ) as Map;
      final uri = Uri.tryParse(response['url'] as String? ?? '');
      final isLocalHttp =
          uri != null &&
          uri.scheme == 'http' &&
          const {'localhost', '127.0.0.1', '10.0.2.2'}.contains(uri.host);
      if (uri == null || !(uri.scheme == 'https' || isLocalHttp)) {
        throw const ApiException('The secure document link is invalid.');
      }
      final opened = await launchUrl(uri, mode: LaunchMode.externalApplication);
      if (!opened && mounted) {
        _showDocumentMessage(
          'Could not open the secure attachment.',
          isError: true,
        );
      }
    } on ApiException catch (error) {
      if (mounted) _showDocumentMessage(error.message, isError: true);
    } catch (_) {
      if (mounted) {
        _showDocumentMessage('Unable to open this attachment.', isError: true);
      }
    } finally {
      if (mounted) setState(() => _openingDocumentId = null);
    }
  }

  void _showDocumentMessage(String message, {bool isError = false}) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(message),
        backgroundColor: isError ? Theme.of(context).colorScheme.error : null,
      ),
    );
  }

  Future<void> _analyzeReport({String locale = 'en'}) async {
    if (_analyzingReport) return;
    setState(() => _analyzingReport = true);
    try {
      final res = await widget.api.post(
        'ai/analyze-medical-report',
        token: widget.token,
        body: {'record_id': widget.record['id'], 'locale': locale},
      );
      if (!mounted || res is! Map) return;
      final data = Map<String, dynamic>.from(res);
      final summary = (data['plain_language_summary'] ?? '').toString();
      final topFindings = (data['top_findings'] as List? ?? []);
      final discussionPoints =
          (data['doctor_discussion_points'] as List? ?? []);
      final followUps = (data['follow_up_questions'] as List? ?? []);

      Color statusColor(String status) => switch (status) {
        'critical' => Colors.amber.shade700,
        'high' || 'low' => Colors.redAccent,
        'normal' => Colors.green.shade600,
        _ => Colors.blueGrey,
      };

      String? nextLocale;
      await showDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: const Text('Report Explanation'),
          content: SingleChildScrollView(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Wrap(
                  spacing: 6,
                  runSpacing: 6,
                  children: [
                    for (final option in const [
                      ('en', 'English'),
                      ('hi', 'हिन्दी'),
                      ('mr', 'मराठी'),
                    ])
                      ChoiceChip(
                        label: Text(option.$2),
                        selected: locale == option.$1,
                        onSelected: (_) {
                          if (option.$1 == locale) return;
                          nextLocale = option.$1;
                          Navigator.of(ctx).pop();
                        },
                      ),
                  ],
                ),
                const SizedBox(height: 10),
                Text(
                  summary,
                  style: const TextStyle(fontWeight: FontWeight.w600),
                ),
                if (topFindings.isNotEmpty) ...[
                  const SizedBox(height: 12),
                  const Text(
                    'Most Important Findings',
                    style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13),
                  ),
                  const SizedBox(height: 6),
                  ...topFindings.map((item) {
                    final m = item as Map;
                    final status = (m['status'] ?? 'unknown').toString();
                    final badge = (m['status_badge'] ?? status).toString();
                    final color = statusColor(status);
                    return Container(
                      width: double.infinity,
                      margin: const EdgeInsets.only(bottom: 8),
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: color.withValues(alpha: 0.1),
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(color: color.withValues(alpha: 0.5)),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            '${m['test_name']}: ${m['result'] ?? '${m['value']} ${m['unit']}'}',
                            style: const TextStyle(fontWeight: FontWeight.bold),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            '$badge · Ref: ${m['reference_range']}',
                            style: TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w600,
                              color: color,
                            ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            (m['explanation'] ?? '').toString(),
                            style: const TextStyle(fontSize: 12.5),
                          ),
                        ],
                      ),
                    );
                  }),
                ],
                if (discussionPoints.isNotEmpty) ...[
                  const SizedBox(height: 8),
                  const Text(
                    'What to Discuss With Your Doctor',
                    style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13),
                  ),
                  const SizedBox(height: 4),
                  ...discussionPoints.map((q) => Text('• $q')),
                ],
                if (followUps.isNotEmpty) ...[
                  const SizedBox(height: 10),
                  const Text(
                    'Helpful Follow-Up Questions',
                    style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13),
                  ),
                  const SizedBox(height: 4),
                  ...followUps.map((q) => Text('• $q')),
                ],
                const SizedBox(height: 10),
                Text(
                  (data['disclaimer'] ?? 'Requires clinician verification.')
                      .toString(),
                  style: const TextStyle(fontSize: 11, color: Colors.blueGrey),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(ctx).pop(),
              child: const Text('Close'),
            ),
          ],
        ),
      );
      if (mounted && nextLocale != null) {
        setState(() => _analyzingReport = false);
        await _analyzeReport(locale: nextLocale!);
        return;
      }
    } on ApiException catch (error) {
      if (mounted) _showDocumentMessage(error.message, isError: true);
    } catch (_) {
      if (mounted) {
        _showDocumentMessage('Unable to summarize this report.', isError: true);
      }
    } finally {
      if (mounted) setState(() => _analyzingReport = false);
    }
  }

  String _documentSize(dynamic value) {
    final bytes = value is int ? value : 0;
    if (bytes >= 1024 * 1024) {
      return '${(bytes / (1024 * 1024)).toStringAsFixed(1)} MiB';
    }
    return '${(bytes / 1024).ceil()} KiB';
  }

  @override
  Widget build(BuildContext context) {
    final notes = widget.record['notes'] as String?;
    final category = recordCategoryLabel(widget.record['category']);
    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  width: 44,
                  height: 44,
                  decoration: BoxDecoration(
                    color: Theme.of(context).colorScheme.primaryContainer,
                    borderRadius: BorderRadius.circular(15),
                  ),
                  child: Icon(
                    Icons.description_outlined,
                    color: Theme.of(context).colorScheme.primary,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        widget.record['title'] as String,
                        style: Theme.of(context).textTheme.titleSmall,
                      ),
                      const SizedBox(height: 8),
                      Wrap(
                        spacing: 8,
                        runSpacing: 6,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        children: [
                          Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 9,
                              vertical: 5,
                            ),
                            decoration: BoxDecoration(
                              color: Theme.of(context)
                                  .colorScheme
                                  .primaryContainer,
                              borderRadius: BorderRadius.circular(20),
                            ),
                            child: Text(
                              category,
                              style: TextStyle(
                                color: Theme.of(context).colorScheme.primary,
                                fontSize: 11,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ),
                          Text(
                            formatDateLabel(widget.record['recorded_on']),
                            style: Theme.of(context).textTheme.bodySmall,
                          ),
                        ],
                      ),
                      if (notes?.isNotEmpty ?? false) ...[
                        const SizedBox(height: 10),
                        Text(
                          notes!,
                          style: Theme.of(context).textTheme.bodyMedium
                              ?.copyWith(
                                color: Theme.of(context)
                                    .colorScheme
                                    .onSurfaceVariant,
                              ),
                        ),
                      ],
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              children: [
                TextButton.icon(
                  onPressed: _toggleDocuments,
                  icon: const Icon(Icons.attach_file_rounded),
                  label: Text(
                    _showDocuments ? 'Hide attachments' : 'Attachments',
                  ),
                ),
                TextButton.icon(
                  onPressed: _analyzingReport ? null : _analyzeReport,
                  icon: const Icon(Icons.auto_awesome_outlined),
                  label: Text(
                    _analyzingReport ? 'Summarizing…' : 'AI Summarize',
                  ),
                ),
                if (widget.allowUpload)
                  FilledButton.tonalIcon(
                    onPressed: _uploading ? null : _uploadDocument,
                    icon: _uploading
                        ? const SizedBox.square(
                            dimension: 16,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.upload_file_outlined),
                    label: Text(_uploading ? 'Uploading…' : 'Attach file'),
                  ),
              ],
            ),
            if (_showDocuments) ...[
              const Divider(height: 12),
              if (_loadingDocuments)
                const LinearProgressIndicator()
              else if (_documentError != null)
                TextButton.icon(
                  onPressed: _loadDocuments,
                  icon: const Icon(Icons.refresh_rounded),
                  label: Text(_documentError!),
                )
              else if (_documents.isEmpty)
                const Text('No attachments for this record yet.')
              else
                ..._documents.map((document) {
                  final id = document['id'] as String;
                  final contentType =
                      document['content_type'] as String? ?? 'Document';
                  final isOpening = _openingDocumentId == id;
                  return ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: const Icon(Icons.insert_drive_file_outlined),
                    title: Text(contentType),
                    subtitle: Text(_documentSize(document['size_bytes'])),
                    trailing: IconButton(
                      tooltip: 'Open secure attachment',
                      onPressed: isOpening
                          ? null
                          : () => _openDocument(document),
                      icon: isOpening
                          ? const SizedBox.square(
                              dimension: 18,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Icon(Icons.open_in_new_rounded),
                    ),
                  );
                }),
            ],
          ],
        ),
      ),
    );
  }
}
