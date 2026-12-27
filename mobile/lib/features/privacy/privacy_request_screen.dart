import 'dart:convert';

import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';
import '../../widgets/shared_widgets.dart';
import 'privacy_request.dart';

class PrivacyRequestScreen extends StatefulWidget {
  const PrivacyRequestScreen({
    required this.api,
    required this.token,
    super.key,
  });

  final MedConnectApi api;
  final String token;

  @override
  State<PrivacyRequestScreen> createState() => _PrivacyRequestScreenState();
}

class _PrivacyRequestScreenState extends State<PrivacyRequestScreen> {
  static const _requestTypes = <String, String>{
    'access': 'Access request',
    'correction': 'Correction request',
    'deletion': 'Deletion request',
  };

  static const _requestTypeDescriptions = <String, String>{
    'access':
        'Request a portable copy of the personal data stored in your account, including your profile, medical records, prescriptions, and visits.',
    'correction':
        'Ask an administrator to review and update inaccurate or incomplete personal information linked to your account.',
    'deletion':
        'Ask an administrator to permanently anonymise your personal data and sign you out of all devices. This cannot be undone.',
  };

  List<PrivacyRequest> _requests = [];
  String _requestType = 'access';
  final TextEditingController _descriptionController = TextEditingController();
  String? _error;
  bool _loading = true;
  bool _submitting = false;
  String? _downloadingExportId;

  @override
  void initState() {
    super.initState();
    _loadRequests();
  }

  @override
  void dispose() {
    _descriptionController.dispose();
    super.dispose();
  }

  Future<void> _loadRequests() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final result = await widget.api.get(
        'privacy/requests',
        token: widget.token,
      );
      final requests = (result as List)
          .map(
            (item) =>
                PrivacyRequest.fromJson(Map<String, dynamic>.from(item as Map)),
          )
          .toList(growable: false);
      if (mounted) setState(() => _requests = requests);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to load privacy requests.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _submitRequest() async {
    // Show a confirmation for deletion requests before submitting.
    if (_requestType == 'deletion') {
      final confirmed = await _confirmDeletion();
      if (confirmed != true) return;
    }

    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final description = _descriptionController.text.trim();
      final result = await widget.api.post(
        'privacy/requests',
        token: widget.token,
        body: {
          'request_type': _requestType,
          if (description.isNotEmpty) 'description': description,
        },
      );
      final request = PrivacyRequest.fromJson(
        Map<String, dynamic>.from(result as Map),
      );
      if (!mounted) return;
      _descriptionController.clear();
      setState(() => _requests = [request, ..._requests]);
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Your request was submitted for review.')),
      );
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to submit your request.');
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  /// Show a two-step confirmation before submitting a deletion request.
  Future<bool?> _confirmDeletion() => showDialog<bool>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: const Text('Request account deletion'),
      content: const Text(
        'A deletion request asks an administrator to anonymise your personal '
        'data. This cannot be undone. You will be signed out immediately once '
        'the request is fulfilled.\n\n'
        'Do you want to continue?',
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(ctx).pop(false),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: () => Navigator.of(ctx).pop(true),
          child: const Text('Submit deletion request'),
        ),
      ],
    ),
  );

  /// Download the completed data export and show it in a dialog.
  Future<void> _downloadExport(PrivacyRequest request) async {
    setState(() => _downloadingExportId = request.id);
    try {
      final result = await widget.api.get(
        'privacy/requests/${Uri.encodeComponent(request.id)}/export',
        token: widget.token,
      );
      if (!mounted) return;
      final pretty = const JsonEncoder.withIndent('  ')
          .convert(result);
      await showDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: const Text('Your data export'),
          content: SizedBox(
            width: double.maxFinite,
            child: SingleChildScrollView(
              child: SelectableText(
                pretty,
                style: Theme.of(ctx).textTheme.bodySmall?.copyWith(
                  fontFamily: 'monospace',
                ),
              ),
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
    } on ApiException catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(error.message)),
        );
      }
    } catch (_) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Unable to download your export.')),
        );
      }
    } finally {
      if (mounted) setState(() => _downloadingExportId = null);
    }
  }

  String _requestTypeLabel(String requestType) =>
      _requestTypes[requestType] ?? 'Privacy request';

  String _statusLabel(String status) => switch (status) {
    'received' => 'Received',
    'in_review' => 'In review',
    'completed' => 'Completed',
    'declined' => 'Declined',
    _ => 'Status unavailable',
  };

  Color _statusColor(BuildContext context, String status) => switch (status) {
    'completed' => Colors.green.shade700,
    'declined' => Colors.red.shade700,
    'in_review' => Colors.orange.shade700,
    _ => Theme.of(context).colorScheme.secondary,
  };

  String _formatDateTime(BuildContext context, DateTime value) {
    final local = value.toLocal();
    final date = MaterialLocalizations.of(context).formatMediumDate(local);
    final time = MaterialLocalizations.of(context)
        .formatTimeOfDay(TimeOfDay.fromDateTime(local));
    return '$date, $time';
  }

  Widget _buildRequestCard(BuildContext context, PrivacyRequest request) {
    final createdAt = _formatDateTime(context, request.createdAt);
    final statusLabel = _statusLabel(request.status);
    final statusColor = _statusColor(context, request.status);
    final isDownloading = _downloadingExportId == request.id;

    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Semantics(
        container: true,
        label:
            '${_requestTypeLabel(request.requestType)}, $statusLabel, submitted $createdAt',
        child: Card(
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Icon(Icons.privacy_tip_outlined),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        _requestTypeLabel(request.requestType),
                        style: Theme.of(context).textTheme.titleSmall,
                      ),
                    ),
                    Chip(
                      label: Text(
                        statusLabel,
                        style: TextStyle(color: statusColor, fontSize: 12),
                      ),
                      side: BorderSide(color: statusColor),
                      backgroundColor: statusColor.withAlpha(20),
                    ),
                  ],
                ),
                const SizedBox(height: 4),
                Text(
                  'Submitted $createdAt',
                  style: Theme.of(context).textTheme.bodySmall,
                ),
                if (request.description != null &&
                    request.description!.isNotEmpty) ...[
                  const SizedBox(height: 6),
                  Text(
                    'Message: ${request.description}',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
                if (request.adminNotes != null) ...[
                  const SizedBox(height: 6),
                  Text(
                    'Note: ${request.adminNotes}',
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(
                      fontStyle: FontStyle.italic,
                    ),
                  ),
                ],
                // Export download button — shown only for completed access requests.
                if (request.hasExportReady) ...[
                  const SizedBox(height: 10),
                  SizedBox(
                    width: double.infinity,
                    child: OutlinedButton.icon(
                      onPressed: isDownloading
                          ? null
                          : () => _downloadExport(request),
                      icon: isDownloading
                          ? SizedBox.square(
                              dimension: 16,
                              child: CircularProgressIndicator(
                                strokeWidth: 2,
                                value:
                                    MediaQuery.disableAnimationsOf(context)
                                        ? 0.28
                                        : null,
                              ),
                            )
                          : const Icon(Icons.download_outlined),
                      label: Text(
                        isDownloading ? 'Downloading…' : 'Download my data',
                      ),
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) => RefreshIndicator(
    onRefresh: _loadRequests,
    child: ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.fromLTRB(18, 12, 18, 24),
      children: [
        const SectionHeading(
          title: 'Privacy requests',
          subtitle: 'Submit and track a request about your personal data.',
        ),
        const SizedBox(height: 12),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Choose a request type',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: 12),
                DropdownButtonFormField<String>(
                  key: const Key('privacy-request-type'),
                  isExpanded: true,
                  initialValue: _requestType,
                  decoration: const InputDecoration(
                    labelText: 'Request type',
                    border: OutlineInputBorder(),
                  ),
                  items: _requestTypes.entries
                      .map(
                        (entry) => DropdownMenuItem<String>(
                          value: entry.key,
                          child: Text(entry.value),
                        ),
                      )
                      .toList(growable: false),
                  onChanged: _submitting
                      ? null
                      : (value) {
                          if (value != null) {
                            setState(() => _requestType = value);
                          }
                        },
                ),
                const SizedBox(height: 12),
                Semantics(
                  liveRegion: true,
                  child: Container(
                    key: const Key('privacy-request-description'),
                    width: double.infinity,
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: Theme.of(context)
                          .colorScheme
                          .primaryContainer
                          .withAlpha(90),
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(
                        color: Theme.of(context)
                            .colorScheme
                            .primary
                            .withAlpha(45),
                      ),
                    ),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Icon(
                          _requestType == 'deletion'
                              ? Icons.warning_amber_rounded
                              : Icons.info_outline,
                          size: 18,
                          color: _requestType == 'deletion'
                              ? Colors.red.shade700
                              : Theme.of(context).colorScheme.primary,
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            _requestTypeDescriptions[_requestType] ?? '',
                            style: Theme.of(context).textTheme.bodySmall,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 14),
                TextField(
                  key: const Key('privacy-request-message'),
                  controller: _descriptionController,
                  enabled: !_submitting,
                  maxLines: 3,
                  minLines: 2,
                  maxLength: 500,
                  textInputAction: TextInputAction.newline,
                  decoration: const InputDecoration(
                    labelText: 'Message for admin (optional)',
                    hintText: 'Briefly describe what you need help with…',
                    border: OutlineInputBorder(),
                    alignLabelWithHint: true,
                  ),
                ),
                const SizedBox(height: 14),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton.icon(
                    onPressed: _submitting ? null : _submitRequest,
                    icon: _submitting
                        ? SizedBox.square(
                            dimension: 18,
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                              value: MediaQuery.disableAnimationsOf(context)
                                  ? 0.28
                                  : null,
                            ),
                          )
                        : const Icon(Icons.send_outlined),
                    label: Text(_submitting ? 'Submitting…' : 'Submit request'),
                  ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        Semantics(
          liveRegion: true,
          child: Text(
            'Submitting a request records your request for review. It does not automatically export, correct, or delete data.',
            style: Theme.of(context).textTheme.bodyMedium,
          ),
        ),
        const SizedBox(height: 20),
        Text('Your requests', style: Theme.of(context).textTheme.titleLarge),
        const SizedBox(height: 10),
        if (_error != null)
          ErrorBanner(message: _error!, onRetry: _loadRequests)
        else if (_loading)
          const LoadingState(message: 'Loading your privacy requests')
        else if (_requests.isEmpty)
          const StatusCard(
            icon: Icons.privacy_tip_outlined,
            title: 'No requests yet',
            subtitle: 'Submitted requests will appear here with their status.',
          )
        else
          ..._requests.map((request) => _buildRequestCard(context, request)),
        if (_error != null) const SizedBox(height: 8),
      ],
    ),
  );
}

