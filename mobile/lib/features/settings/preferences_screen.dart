import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';

class PreferencesScreen extends StatefulWidget {
  const PreferencesScreen({required this.api, required this.token, super.key});
  final MedConnectApi api;
  final String token;

  @override
  State<PreferencesScreen> createState() => _PreferencesScreenState();
}

class _PreferencesScreenState extends State<PreferencesScreen> {
  final Map<String, dynamic> _values = {
    'locale': 'en',
    'large_text': false,
    'high_contrast': false,
    'appointment_reminders_enabled': true,
    'message_notifications_enabled': true,
    'push_notifications_enabled': true,
  };
  bool _loading = true;
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final response = await widget.api.get('preferences', token: widget.token);
      if (mounted) {
        setState(
          () => _values.addAll(Map<String, dynamic>.from(response as Map)),
        );
      }
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _save() async {
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      final response = await widget.api.put(
        'preferences',
        token: widget.token,
        body: {
          for (final key in _values.keys.where((key) => key != 'user_id'))
            key: _values[key],
        },
      );
      if (mounted) {
        Navigator.pop(context, Map<String, dynamic>.from(response as Map));
      }
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Preferences')),
    body: _loading
        ? const Center(child: CircularProgressIndicator())
        : ListView(
            padding: const EdgeInsets.all(20),
            children: [
              _toggle(
                'Larger text',
                'large_text',
                'Increase text size throughout the app.',
              ),
              _toggle(
                'High contrast',
                'high_contrast',
                'Use stronger contrast for readability.',
              ),
              const Divider(height: 30),
              _toggle(
                'Appointment reminders',
                'appointment_reminders_enabled',
                'Allow reminders for upcoming visits.',
              ),
              _toggle(
                'Message notifications',
                'message_notifications_enabled',
                'Notify me when a care-team message arrives.',
              ),
              _toggle(
                'Push notifications',
                'push_notifications_enabled',
                'Allow push notifications on this device.',
              ),
              if (_error != null)
                Padding(
                  padding: const EdgeInsets.only(top: 12),
                  child: Text(
                    _error!,
                    style: TextStyle(
                      color: Theme.of(context).colorScheme.error,
                    ),
                  ),
                ),
              const SizedBox(height: 18),
              FilledButton(
                onPressed: _saving ? null : _save,
                child: Text(_saving ? 'Saving…' : 'Save preferences'),
              ),
            ],
          ),
  );

  Widget _toggle(String title, String key, String subtitle) =>
      SwitchListTile.adaptive(
        contentPadding: EdgeInsets.zero,
        title: Text(title),
        subtitle: Text(subtitle),
        value: _values[key] as bool? ?? false,
        onChanged: (value) => setState(() => _values[key] = value),
      );
}
