import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';
import '../../services/profile_photo_cache.dart';
import '../../theme/medconnect_design_system.dart';
import '../../widgets/glass_components.dart';
import '../../widgets/profile_photo_avatar.dart';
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
  bool _photoBusy = false;
  String? _error;
  String? _photoUrl;
  String? _photoUserId;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final preferences = await widget.api.get(
        'preferences',
        token: widget.token,
      );
      if (mounted) {
        setState(
          () => _values.addAll(Map<String, dynamic>.from(preferences as Map)),
        );
      }
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
    try {
      final profile = await widget.api.get('profile', token: widget.token);
      if (mounted) {
        final profileData = Map<String, dynamic>.from(profile as Map);
        setState(() {
          _photoUrl = profileData['photo_url'] as String?;
          _photoUserId = profileData['user_id'] as String?;
        });
      }
    } on ApiException catch (error) {
      if (mounted && error.statusCode != 404) {
        setState(() => _error = error.message);
      }
    }
  }

  Future<void> _choosePhoto() async {
    try {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.image,
        allowMultiple: false,
        withData: true,
      );
      if (!mounted || result == null || result.files.isEmpty) return;
      final file = result.files.single;
      final bytes = file.bytes;
      if (bytes == null || bytes.isEmpty) {
        setState(
          () => _error = 'Could not read that image. Choose another one.',
        );
        return;
      }
      setState(() {
        _photoBusy = true;
        _error = null;
      });
      final response = await widget.api.postMultipart(
        path: 'profile/photo',
        token: widget.token,
        bytes: bytes,
        filename: file.name,
        contentType: _imageContentType(file.extension),
      );
      if (mounted) {
        final profileData = Map<String, dynamic>.from(response as Map);
        final userId = profileData['user_id'] as String? ?? _photoUserId;
        if (userId != null) await ProfilePhotoCache.evict(userId);
        if (!mounted) return;
        setState(() {
          _photoUserId = userId;
          _photoUrl = profileData['photo_url'] as String?;
        });
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(const SnackBar(content: Text('Profile photo updated.')));
      }
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _photoBusy = false);
    }
  }

  String _imageContentType(String? extension) =>
      switch (extension?.toLowerCase()) {
        'png' => 'image/png',
        'webp' => 'image/webp',
        _ => 'image/jpeg',
      };

  Future<void> _removePhoto() async {
    setState(() {
      _photoBusy = true;
      _error = null;
    });
    try {
      await widget.api.delete('profile/photo', token: widget.token);
      final userId = _photoUserId;
      if (userId != null) await ProfilePhotoCache.evict(userId);
      if (mounted) setState(() => _photoUrl = null);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _photoBusy = false);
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
                child: Row(
                  children: [
                    _profilePhoto(),
                    const SizedBox(width: MedConnectTokens.space4),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'Profile photo',
                            style: Theme.of(context).textTheme.titleMedium,
                          ),
                          const SizedBox(height: 4),
                          const Text('JPEG, PNG, or WebP image; up to 5 MB.'),
                          const SizedBox(height: 8),
                          Wrap(
                            spacing: 8,
                            children: [
                              TextButton.icon(
                                onPressed: _photoBusy ? null : _choosePhoto,
                                icon: _photoBusy
                                    ? const SizedBox(
                                        width: 16,
                                        height: 16,
                                        child: CircularProgressIndicator(
                                          strokeWidth: 2,
                                        ),
                                      )
                                    : const Icon(Icons.add_a_photo_outlined),
                                label: Text(
                                  _photoUrl == null
                                      ? 'Add photo'
                                      : 'Change photo',
                                ),
                              ),
                              if (_photoUrl != null)
                                TextButton(
                                  onPressed: _photoBusy ? null : _removePhoto,
                                  child: const Text('Remove'),
                                ),
                            ],
                          ),
                        ],
                      ),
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

  Widget _profilePhoto() => _photoBusy
      ? CircleAvatar(
          radius: 38,
          backgroundColor: Theme.of(context).colorScheme.primaryContainer,
          child: const SizedBox(
            width: 26,
            height: 26,
            child: CircularProgressIndicator(strokeWidth: 2),
          ),
        )
      : ProfilePhotoAvatar(
          userId: _photoUserId ?? 'current-profile',
          imageUrl: _photoUrl,
          radius: 38,
          fallbackLabel: '',
        );
}
