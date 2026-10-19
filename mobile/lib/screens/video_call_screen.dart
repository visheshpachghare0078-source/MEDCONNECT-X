import 'dart:async';

import 'package:daily_flutter/daily_flutter.dart';
import 'package:flutter/material.dart';

import '../services/medconnect_api.dart';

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
  final _localVideo = VideoViewController();
  final _remoteVideo = VideoViewController();
  CallClient? _client;
  StreamSubscription<dynamic>? _events;
  bool _loading = true;
  bool _cameraOn = true;
  bool _microphoneOn = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    unawaited(_join());
  }

  Future<void> _join() async {
    try {
      final response = await widget.api.post(
        'appointments/${widget.appointmentId}/video-session',
        token: widget.token,
      );
      final session = Map<String, dynamic>.from(response as Map);
      final client = await CallClient.create();
      _client = client;
      await client.setInputsEnabled(camera: true, microphone: true);
      _events = client.events.listen((_) => unawaited(_refreshVideoTracks()));
      await client.join(
        url: Uri.parse(session['url'] as String),
        token: session['token'] as String,
      );
      await _refreshVideoTracks();
      if (mounted) setState(() => _loading = false);
    } on ApiException catch (error) {
      _showError(error.message);
    } catch (_) {
      _showError(
        'Could not start the video call. Check your connection and try again.',
      );
    }
  }

  Future<void> _refreshVideoTracks() async {
    final client = _client;
    if (client == null) return;
    final local = client.participants.local.media?.camera.track;
    final remotes = client.participants.remote.values;
    final remote = remotes.isEmpty ? null : remotes.first.media?.camera.track;
    await Future.wait([
      _localVideo.setTrack(local),
      _remoteVideo.setTrack(remote),
    ]);
    if (mounted) setState(() {});
  }

  void _showError(String message) {
    if (!mounted) return;
    setState(() {
      _error = message;
      _loading = false;
    });
  }

  Future<void> _toggleCamera() async {
    final next = !_cameraOn;
    try {
      await _client?.setInputsEnabled(camera: next);
      if (mounted) setState(() => _cameraOn = next);
    } catch (_) {
      _showError('Could not change the camera setting.');
    }
  }

  Future<void> _toggleMicrophone() async {
    final next = !_microphoneOn;
    try {
      await _client?.setInputsEnabled(microphone: next);
      if (mounted) setState(() => _microphoneOn = next);
    } catch (_) {
      _showError('Could not change the microphone setting.');
    }
  }

  Future<void> _leave() async {
    try {
      await _client?.leave();
    } finally {
      if (mounted) Navigator.of(context).pop();
    }
  }

  @override
  void dispose() {
    unawaited(_events?.cancel());
    _localVideo.dispose();
    _remoteVideo.dispose();
    final client = _client;
    if (client != null) {
      unawaited(client.leave().whenComplete(client.dispose));
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final remote = _client?.participants.remote.values;
    final hasRemoteVideo =
        remote != null &&
        remote.isNotEmpty &&
        remote.first.media?.camera.track != null;

    return Scaffold(
      backgroundColor: const Color(0xff10212b),
      appBar: AppBar(
        backgroundColor: const Color(0xff10212b),
        foregroundColor: Colors.white,
        title: Text(widget.peerName),
        actions: [
          IconButton(
            tooltip: 'End call',
            onPressed: _leave,
            icon: const Icon(Icons.call_end_rounded),
          ),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(24),
                  child: Stack(
                    fit: StackFit.expand,
                    children: [
                      if (hasRemoteVideo)
                        VideoView(
                          controller: _remoteVideo,
                          fit: VideoViewFit.cover,
                        )
                      else
                        _CallPlaceholder(
                          icon: _error == null
                              ? Icons.person_outline_rounded
                              : Icons.videocam_off_outlined,
                          message:
                              _error ??
                              (_loading
                                  ? 'Connecting to your visit…'
                                  : 'Waiting for ${widget.peerName} to join'),
                        ),
                      if (_client != null)
                        Positioned(
                          right: 14,
                          top: 14,
                          width: 112,
                          height: 156,
                          child: ClipRRect(
                            borderRadius: BorderRadius.circular(16),
                            child: DecoratedBox(
                              decoration: const BoxDecoration(
                                color: Color(0xff29414d),
                              ),
                              child: VideoView(
                                controller: _localVideo,
                                fit: VideoViewFit.cover,
                              ),
                            ),
                          ),
                        ),
                      if (_loading)
                        const Center(
                          child: CircularProgressIndicator(color: Colors.white),
                        ),
                    ],
                  ),
                ),
              ),
            ),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 20,
                  vertical: 8,
                ),
                child: Text(
                  _error!,
                  style: const TextStyle(color: Color(0xffffb7b7)),
                  textAlign: TextAlign.center,
                ),
              ),
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  _CallControl(
                    icon: _microphoneOn
                        ? Icons.mic_rounded
                        : Icons.mic_off_rounded,
                    label: _microphoneOn ? 'Mute' : 'Unmute',
                    onPressed: _loading ? null : _toggleMicrophone,
                  ),
                  const SizedBox(width: 20),
                  _CallControl(
                    icon: _cameraOn
                        ? Icons.videocam_rounded
                        : Icons.videocam_off_rounded,
                    label: _cameraOn ? 'Camera off' : 'Camera on',
                    onPressed: _loading ? null : _toggleCamera,
                  ),
                  const SizedBox(width: 20),
                  _CallControl(
                    icon: Icons.call_end_rounded,
                    label: 'End call',
                    color: const Color(0xffc74343),
                    onPressed: _leave,
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _CallPlaceholder extends StatelessWidget {
  const _CallPlaceholder({required this.icon, required this.message});

  final IconData icon;
  final String message;

  @override
  Widget build(BuildContext context) => ColoredBox(
    color: const Color(0xff203641),
    child: Center(
      child: Padding(
        padding: const EdgeInsets.all(28),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, color: Colors.white70, size: 56),
            const SizedBox(height: 14),
            Text(
              message,
              style: const TextStyle(color: Colors.white, fontSize: 16),
              textAlign: TextAlign.center,
            ),
          ],
        ),
      ),
    ),
  );
}

class _CallControl extends StatelessWidget {
  const _CallControl({
    required this.icon,
    required this.label,
    required this.onPressed,
    this.color = const Color(0xff29414d),
  });

  final IconData icon;
  final String label;
  final VoidCallback? onPressed;
  final Color color;

  @override
  Widget build(BuildContext context) => Column(
    mainAxisSize: MainAxisSize.min,
    children: [
      IconButton.filled(
        onPressed: onPressed,
        style: IconButton.styleFrom(
          backgroundColor: color,
          foregroundColor: Colors.white,
          minimumSize: const Size(58, 58),
        ),
        icon: Icon(icon),
      ),
      const SizedBox(height: 6),
      Text(label, style: const TextStyle(color: Colors.white70, fontSize: 12)),
    ],
  );
}
