import 'package:flutter/material.dart';
import 'package:zego_uikit_prebuilt_call/zego_uikit_prebuilt_call.dart';

import '../services/medconnect_api.dart';

class VideoCallScreen extends StatefulWidget {
  const VideoCallScreen({
    required this.api,
    required this.token,
    required this.appointmentId,
    required this.peerName,
    this.userId = '',
    this.userName = '',
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final String appointmentId;
  final String peerName;
  final String userId;
  final String userName;

  @override
  State<VideoCallScreen> createState() => _VideoCallScreenState();
}

class _VideoCallScreenState extends State<VideoCallScreen> {
  static const int _zegoAppId = int.fromEnvironment('ZEGO_APP_ID');
  static const String _zegoAppSign = String.fromEnvironment('ZEGO_APP_SIGN');

  bool _loading = true;
  String? _error;
  String? _callId;
  String? _sessionToken;

  @override
  void initState() {
    super.initState();
    _createSession();
  }

  Future<void> _createSession() async {
    try {
      final response = await widget.api.post(
        'appointments/${Uri.encodeComponent(widget.appointmentId)}/video-session',
        token: widget.token,
      );
      final payload = Map<String, dynamic>.from(response as Map);
      final callId = payload['call_id'] as String? ?? _callIdFromUrl(payload);
      if (callId == null || callId.isEmpty) {
        throw const ApiException(
          'This video provider is not supported by the mobile app.',
        );
      }
      if (_zegoAppId <= 0 || _zegoAppSign.isEmpty) {
        throw const ApiException(
          'Video calling is not configured in this app build.',
        );
      }
      if (_sanitizedUserId == null) {
        throw const ApiException(
          'Your account identity is unavailable. Please sign in again.',
        );
      }
      if (!mounted) {
        return;
      }
      setState(() {
        _callId = callId;
        _sessionToken = payload['token'] as String?;
        _loading = false;
      });
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          _error = _formatApiError(error);
          _loading = false;
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() {
          _error = 'Unable to start the video call. Please try again.';
          _loading = false;
        });
      }
    }
  }

  String? _callIdFromUrl(Map<String, dynamic> payload) {
    final uri = Uri.tryParse(payload['url'] as String? ?? '');
    return uri?.scheme == 'zego' && uri?.host == 'room'
        ? uri!.pathSegments.firstOrNull
        : null;
  }

  String _formatApiError(ApiException error) {
    final retryAfter = error.retryAfter;
    if (error.statusCode != 429 || retryAfter == null) {
      return error.message;
    }
    final minutes = retryAfter.inMinutes;
    final seconds = retryAfter.inSeconds % 60;
    final wait = minutes > 0
        ? '$minutes minute${minutes == 1 ? '' : 's'}'
        : '$seconds second${seconds == 1 ? '' : 's'}';
    return 'Too many video requests. Please wait about $wait before trying again.';
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) {
      return const _MeetingLoading();
    }
    if (_error != null || _callId == null) {
      return _MeetingError(
        message: _error ?? 'Unable to start the video call.',
        retryDisabled: _error?.startsWith('Too many video requests.') == true,
        onRetry: () {
          setState(() {
            _loading = true;
            _error = null;
          });
          _createSession();
        },
      );
    }

    final sanitizedUserId = _sanitizedUserId!;
    final effectiveUserName = widget.userName.isNotEmpty
        ? widget.userName
        : 'Participant';
    final config = ZegoUIKitPrebuiltCallConfig.oneOnOneVideoCall();
    config
      ..turnOnCameraWhenJoining = true
      ..turnOnMicrophoneWhenJoining = true
      ..audioVideoView.showUserNameOnView = true
      ..audioVideoView.useVideoViewAspectFill = true;
    config.topMenuBar
      ..title = 'Consultation with ${widget.peerName}'
      ..style = ZegoCallMenuBarStyle.dark
      ..hideAutomatically = false
      ..backgroundColor = const Color(0xcc202124)
      ..height = 64
      ..padding = const EdgeInsets.symmetric(horizontal: 16);
    config.bottomMenuBar
      ..style = ZegoCallMenuBarStyle.dark
      ..hideAutomatically = false
      ..backgroundColor = const Color(0xe6202124)
      ..height = 92
      ..padding = const EdgeInsets.symmetric(horizontal: 24, vertical: 14)
      ..buttons = [
        ZegoCallMenuBarButtonName.toggleMicrophoneButton,
        ZegoCallMenuBarButtonName.toggleCameraButton,
        ZegoCallMenuBarButtonName.switchAudioOutputButton,
        ZegoCallMenuBarButtonName.hangUpButton,
      ]
      ..maxCount = 4;

    return SafeArea(
      child: Scaffold(
        backgroundColor: const Color(0xff202124),
        body: ZegoUIKitPrebuiltCall(
          appID: _zegoAppId,
          appSign: _zegoAppSign,
          token: _sessionToken ?? '',
          userID: sanitizedUserId,
          userName: effectiveUserName,
          callID: _callId!,
          config: config,
        ),
      ),
    );
  }

  String? get _sanitizedUserId {
    final userId = widget.userId.trim();
    if (userId.isEmpty) {
      return null;
    }
    final sanitized = userId.replaceAll(RegExp(r'[^a-zA-Z0-9_]'), '_');
    return sanitized.isEmpty ? null : sanitized;
  }
}

class _MeetingLoading extends StatelessWidget {
  const _MeetingLoading();

  @override
  Widget build(BuildContext context) => const Scaffold(
    backgroundColor: Color(0xff202124),
    body: Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.videocam_rounded, color: Color(0xff8ab4f8), size: 42),
          SizedBox(height: 18),
          CircularProgressIndicator(color: Color(0xff8ab4f8)),
          SizedBox(height: 18),
          Text(
            'Joining consultation…',
            style: TextStyle(color: Colors.white, fontSize: 16),
          ),
        ],
      ),
    ),
  );
}

class _MeetingError extends StatelessWidget {
  const _MeetingError({
    required this.message,
    required this.retryDisabled,
    required this.onRetry,
  });

  final String message;
  final bool retryDisabled;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) => Scaffold(
    backgroundColor: const Color(0xff202124),
    appBar: AppBar(
      backgroundColor: const Color(0xff202124),
      foregroundColor: Colors.white,
      title: const Text('Consultation'),
    ),
    body: Center(
      child: Padding(
        padding: const EdgeInsets.all(28),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(
              Icons.videocam_off_rounded,
              color: Color(0xfff28b82),
              size: 52,
            ),
            const SizedBox(height: 18),
            const Text(
              'Couldn’t join the meeting',
              style: TextStyle(
                color: Colors.white,
                fontSize: 20,
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 10),
            Text(
              message,
              textAlign: TextAlign.center,
              style: const TextStyle(color: Color(0xffbdc1c6), height: 1.4),
            ),
            const SizedBox(height: 22),
            FilledButton.icon(
              onPressed: retryDisabled ? null : onRetry,
              icon: const Icon(Icons.refresh_rounded),
              label: const Text('Try again'),
              style: FilledButton.styleFrom(
                backgroundColor: const Color(0xff8ab4f8),
                foregroundColor: const Color(0xff202124),
              ),
            ),
          ],
        ),
      ),
    ),
  );
}
