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
      final uri = Uri.tryParse(payload['url'] as String? ?? '');
      final callId = uri?.scheme == 'zego' && uri?.host == 'room'
          ? uri!.pathSegments.firstOrNull
          : null;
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
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    if (_error != null || _callId == null) {
      return Scaffold(
        appBar: AppBar(title: const Text('Video consultation')),
        body: Center(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.videocam_off_outlined, size: 48),
                const SizedBox(height: 16),
                Text(_error ?? 'Unable to start the video call.'),
                const SizedBox(height: 16),
                FilledButton.icon(
                  onPressed:
                      _error?.startsWith('Too many video requests.') == true
                      ? null
                      : () {
                          setState(() {
                            _loading = true;
                            _error = null;
                          });
                          _createSession();
                        },
                  icon: const Icon(Icons.refresh_rounded),
                  label: const Text('Try again'),
                ),
              ],
            ),
          ),
        ),
      );
    }

    final sanitizedUserId = widget.userId.isNotEmpty
        ? widget.userId.replaceAll(RegExp(r'[^a-zA-Z0-9_]'), '_')
        : 'user_${widget.appointmentId.hashCode.abs() % 10000}';
    final effectiveUserName = widget.userName.isNotEmpty
        ? widget.userName
        : 'Participant';
    final config = ZegoUIKitPrebuiltCallConfig.oneOnOneVideoCall();
    config.topMenuBar.title = 'Consultation with ${widget.peerName}';

    return SafeArea(
      child: Scaffold(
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
}
