import 'dart:async';

import 'package:daily_flutter/daily_flutter.dart';
import 'package:flutter/material.dart';
import 'package:permission_handler/permission_handler.dart';

import '../services/medconnect_api.dart';
import '../theme/medconnect_design_system.dart';
import '../widgets/glass_components.dart';

class VideoCallScreen extends StatefulWidget {
  const VideoCallScreen({
    required this.api,
    required this.token,
    required this.appointmentId,
    required this.peerName,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final String appointmentId;
  final String peerName;

  @override
  State<VideoCallScreen> createState() => _VideoCallScreenState();
}

class _VideoCallScreenState extends State<VideoCallScreen> {
  CallClient? _client;
  StreamSubscription<Event>? _events;
  final _localVideo = VideoViewController();
  final _remoteVideo = VideoViewController();
  bool _loading = true;
  bool _cameraEnabled = true;
  bool _microphoneEnabled = true;
  bool _joined = false;
  String? _error;

  Participant? get _remoteParticipant =>
      _client?.participants.remote.values.firstOrNull;

  @override
  void initState() {
    super.initState();
    unawaited(_startCall());
  }

  Future<void> _startCall() async {
    var failureStage = 'requesting camera and microphone access';
    try {
      final permissions = await [
        Permission.camera,
        Permission.microphone,
      ].request();
      if (permissions.values.any((status) => !status.isGranted)) {
        final permanentlyDenied = permissions.values.any(
          (status) => status.isPermanentlyDenied,
        );
        _showError(
          permanentlyDenied
              ? 'Allow camera and microphone access for MEDCONNECT X in your phone settings, then try again.'
              : 'Camera and microphone access are needed to start the video call.',
        );
        return;
      }

      // This API checks appointment participation, status, and the permitted join window.
      failureStage = 'checking the appointment video session';
      final response = await widget.api.post(
        'appointments/${widget.appointmentId}/video-session',
        token: widget.token,
      );
      if (response is! Map<String, dynamic> ||
          response['url'] is! String ||
          response['token'] is! String) {
        throw const FormatException(
          'The video service returned an invalid session.',
        );
      }

      failureStage = 'connecting to the video provider';
      final client = await CallClient.create();
      _client = client;
      _events = client.events.listen((_) {
        if (mounted) setState(() {});
        unawaited(_refreshVideoTracks());
      });
      await client.setInputsEnabled(camera: true, microphone: true);
      await client.join(
        url: Uri.parse(response['url'] as String),
        token: response['token'] as String,
      );
      await _refreshVideoTracks();
      if (!mounted) return;
      setState(() {
        _joined = true;
        _loading = false;
      });
    } on ApiException catch (error) {
      _showError(error.message);
    } catch (error) {
      debugPrint(
        'Video call startup failed during $failureStage (${error.runtimeType}).',
      );
      _showError(
        'Could not start the video call while $failureStage. Check your internet connection and try again.',
      );
    }
  }

  Future<void> _refreshVideoTracks() async {
    final client = _client;
    if (client == null) return;
    final localTrack = client.participants.local.media?.camera.track;
    final remoteTrack = _remoteParticipant?.media?.camera.track;
    try {
      await _localVideo.setTrack(localTrack);
      await _remoteVideo.setTrack(remoteTrack);
    } catch (_) {
      // Tracks can disappear while a participant is joining or changing camera state.
    }
  }

  void _showError(String message) {
    if (!mounted) return;
    setState(() {
      _error = message;
      _loading = false;
    });
  }

  Future<void> _toggleCamera() async {
    final next = !_cameraEnabled;
    try {
      await _client?.setInputsEnabled(camera: next);
      if (mounted) setState(() => _cameraEnabled = next);
    } catch (_) {
      _showControlError('Camera could not be changed. Check app permissions.');
    }
  }

  Future<void> _toggleMicrophone() async {
    final next = !_microphoneEnabled;
    try {
      await _client?.setInputsEnabled(microphone: next);
      if (mounted) setState(() => _microphoneEnabled = next);
    } catch (_) {
      _showControlError(
        'Microphone could not be changed. Check app permissions.',
      );
    }
  }

  void _showControlError(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _endCall() async {
    final client = _client;
    _client = null;
    await _events?.cancel();
    _events = null;
    if (client != null) {
      await _releaseClient(client);
    }
    if (mounted) Navigator.of(context).pop();
  }

  Future<void> _releaseClient(CallClient client) async {
    try {
      await client.leave();
    } catch (_) {
      // Cleanup should still run when the provider has already disconnected.
    }
    try {
      await client.dispose();
    } catch (_) {
      // The route is closing; there is no useful recovery action for a native teardown error.
    }
  }

  @override
  void dispose() {
    unawaited(_events?.cancel());
    final client = _client;
    if (client != null) {
      unawaited(_releaseClient(client));
    }
    _localVideo.dispose();
    _remoteVideo.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: MedConnectTokens.videoBackground,
      appBar: AppBar(
        backgroundColor: MedConnectTokens.videoBackground,
        foregroundColor: Colors.white,
        title: Text(widget.peerName),
        actions: [
          if (_joined)
            Padding(
              padding: const EdgeInsets.only(right: 16),
              child: Center(
                child: AnimatedSwitcher(
                  duration: MediaQuery.disableAnimationsOf(context)
                      ? Duration.zero
                      : MedConnectTokens.normal,
                  child: Text(
                    _remoteParticipant == null
                        ? 'Waiting for participant'
                        : 'Connected',
                    key: ValueKey(_remoteParticipant != null),
                  ),
                ),
              ),
            ),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator(color: Colors.white))
          : _error != null
          ? _ErrorView(
              message: _error!,
              onBack: () => Navigator.of(context).pop(),
            )
          : Column(
              children: [
                Expanded(
                  child: Padding(
                    padding: const EdgeInsets.all(MedConnectTokens.space4),
                    child: Column(
                      children: [
                        Expanded(
                          flex: 3,
                          child: _VideoTile(
                            controller: _remoteVideo,
                            label: widget.peerName,
                            emptyMessage:
                                'Waiting for ${widget.peerName} to join…',
                            hasTrack:
                                _remoteParticipant?.media?.camera.track != null,
                          ),
                        ),
                        const SizedBox(height: MedConnectTokens.space3),
                        Expanded(
                          flex: 2,
                          child: _VideoTile(
                            controller: _localVideo,
                            label: 'You',
                            emptyMessage: 'Camera is off',
                            hasTrack:
                                _client
                                    ?.participants
                                    .local
                                    .media
                                    ?.camera
                                    .track !=
                                null,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                SafeArea(
                  top: false,
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(16, 0, 16, 20),
                    child: GlassCard(
                      tint: MedConnectTokens.videoSurface,
                      borderRadius: MedConnectTokens.radiusHero,
                      padding: const EdgeInsets.symmetric(
                        horizontal: MedConnectTokens.space5,
                        vertical: MedConnectTokens.space3,
                      ),
                      child: Wrap(
                        alignment: WrapAlignment.center,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        spacing: MedConnectTokens.space5,
                        children: [
                          _CallControl(
                            icon: _microphoneEnabled
                                ? Icons.mic
                                : Icons.mic_off,
                            label: _microphoneEnabled ? 'Mute' : 'Unmute',
                            onPressed: _toggleMicrophone,
                          ),
                          _CallControl(
                            icon: _cameraEnabled
                                ? Icons.videocam
                                : Icons.videocam_off,
                            label: _cameraEnabled ? 'Camera off' : 'Camera on',
                            onPressed: _toggleCamera,
                          ),
                          _CallControl(
                            icon: Icons.call_end,
                            label: 'End call',
                            color: Theme.of(context).colorScheme.error,
                            onPressed: _endCall,
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ],
            ),
    );
  }
}

class _VideoTile extends StatelessWidget {
  const _VideoTile({
    required this.controller,
    required this.label,
    required this.emptyMessage,
    required this.hasTrack,
  });

  final VideoViewController controller;
  final String label;
  final String emptyMessage;
  final bool hasTrack;

  @override
  Widget build(BuildContext context) {
    return RepaintBoundary(
      child: Container(
        padding: const EdgeInsets.all(1),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(MedConnectTokens.radiusLarge),
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [
              Theme.of(context).colorScheme.primary.withValues(alpha: .72),
              Colors.white.withValues(alpha: .12),
            ],
          ),
          boxShadow: const [
            BoxShadow(
              color: Color(0x33000000),
              blurRadius: MedConnectTokens.elevationCard,
              offset: Offset(0, 8),
            ),
          ],
        ),
        child: ClipRRect(
          borderRadius: BorderRadius.circular(MedConnectTokens.radiusLarge - 1),
          child: Stack(
            fit: StackFit.expand,
            children: [
              Container(color: MedConnectTokens.videoSurface),
              if (hasTrack)
                VideoView(controller: controller, fit: VideoViewFit.cover),
              if (!hasTrack)
                Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Icon(
                        Icons.person_outline,
                        color: Colors.white54,
                        size: 48,
                      ),
                      const SizedBox(height: 8),
                      Text(
                        emptyMessage,
                        style: const TextStyle(color: Colors.white70),
                      ),
                    ],
                  ),
                ),
              Positioned(
                left: 12,
                bottom: 12,
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    color: Colors.black54,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 10,
                      vertical: 6,
                    ),
                    child: Text(
                      label,
                      style: const TextStyle(color: Colors.white),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _CallControl extends StatelessWidget {
  const _CallControl({
    required this.icon,
    required this.label,
    required this.onPressed,
    this.color,
  });

  final IconData icon;
  final String label;
  final Future<void> Function() onPressed;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        IconButton.filled(
          onPressed: () => unawaited(onPressed()),
          style: IconButton.styleFrom(
            minimumSize: const Size(
              MedConnectTokens.touchTarget,
              MedConnectTokens.touchTarget,
            ),
            backgroundColor: color ?? Colors.white24,
            foregroundColor: Colors.white,
          ),
          icon: Icon(icon),
        ),
        const SizedBox(height: 4),
        Text(
          label,
          style: const TextStyle(color: Colors.white70, fontSize: 12),
        ),
      ],
    );
  }
}

class _ErrorView extends StatelessWidget {
  const _ErrorView({required this.message, required this.onBack});

  final String message;
  final VoidCallback onBack;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(
              Icons.videocam_off_outlined,
              size: 64,
              color: Colors.white54,
            ),
            const SizedBox(height: MedConnectTokens.space4),
            Text(
              message,
              textAlign: TextAlign.center,
              style: const TextStyle(color: Colors.white, fontSize: 16),
            ),
            const SizedBox(height: MedConnectTokens.space6),
            FilledButton.tonal(onPressed: onBack, child: const Text('Go back')),
          ],
        ),
      ),
    );
  }
}
