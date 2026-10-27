import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';
import '../../theme/medconnect_design_system.dart';
import '../../widgets/glass_components.dart';
import '../../widgets/shared_widgets.dart';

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
    appBar: GlassAppBar(
      child: Row(
        children: [
          IconButton(
            tooltip: 'Back',
            onPressed: () => Navigator.of(context).maybePop(),
            icon: const Icon(Icons.arrow_back_rounded),
          ),
          const SizedBox(width: MedConnectTokens.space2),
          Text('Preferences', style: Theme.of(context).textTheme.titleLarge),
        ],
      ),
    ),
    body: _loading
        ? const LoadingState(message: 'Loading your preferences')
        : ListView(
            padding: const EdgeInsets.all(MedConnectTokens.space5),
            children: [
              GlassCard(
                blur: true,
                padding: const EdgeInsets.symmetric(
                  horizontal: MedConnectTokens.space4,
                  vertical: MedConnectTokens.space2,
                ),
                child: Column(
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
                  ],
                ),
              ),
              const SizedBox(height: MedConnectTokens.space4),
              GlassCard(
                blur: true,
                padding: const EdgeInsets.symmetric(
                  horizontal: MedConnectTokens.space4,
                  vertical: MedConnectTokens.space2,
                ),
                child: Column(
                  children: [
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
                  ],
                ),
              ),
              if (_error != null)
                Padding(
                  padding: const EdgeInsets.only(top: MedConnectTokens.space3),
                  child: Text(
                    _error!,
                    style: TextStyle(
                      color: Theme.of(context).colorScheme.error,
                    ),
                  ),
                ),
              const SizedBox(height: MedConnectTokens.space4),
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
