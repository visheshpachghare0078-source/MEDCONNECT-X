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

  List<PrivacyRequest> _requests = [];
  String _requestType = 'access';
  String? _error;
  bool _loading = true;
  bool _submitting = false;

  @override
  void initState() {
    super.initState();
    _loadRequests();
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
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final result = await widget.api.post(
        'privacy/requests',
        token: widget.token,
        body: {'request_type': _requestType},
      );
      final request = PrivacyRequest.fromJson(
        Map<String, dynamic>.from(result as Map),
      );
      if (!mounted) return;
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

  String _requestTypeLabel(String requestType) =>
      _requestTypes[requestType] ?? 'Privacy request';

  String _statusLabel(String status) => switch (status) {
    'received' => 'Received',
    'in_review' => 'In review',
    'completed' => 'Completed',
    'declined' => 'Declined',
    _ => 'Status unavailable',
  };

  String _formatDateTime(BuildContext context, DateTime value) {
    final local = value.toLocal();
    final date = MaterialLocalizations.of(context).formatMediumDate(local);
    final time = MaterialLocalizations.of(context)
        .formatTimeOfDay(TimeOfDay.fromDateTime(local));
    return '$date, $time';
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
          ..._requests.map((request) {
            final createdAt = _formatDateTime(context, request.createdAt);
            final status = _statusLabel(request.status);
            return Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: Semantics(
                container: true,
                label:
                    '${_requestTypeLabel(request.requestType)}, $status, submitted $createdAt',
                child: Card(
                  child: ListTile(
                    leading: const Icon(Icons.privacy_tip_outlined),
                    title: Text(_requestTypeLabel(request.requestType)),
                    subtitle: Text('Submitted $createdAt'),
                    trailing: Chip(label: Text(status)),
                  ),
                ),
              ),
            );
          }),
        if (_error != null) const SizedBox(height: 8),
      ],
    ),
  );
}
