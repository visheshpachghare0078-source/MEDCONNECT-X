import 'package:flutter/material.dart';
import 'package:zego_uikit_prebuilt_call/zego_uikit_prebuilt_call.dart';

import '../services/medconnect_api.dart';

class VideoCallScreen extends StatefulWidget {
  const VideoCallScreen({
    required this.api,
    required this.token,
    required this.appointmentId,
    required this.peerName,
    this.userId,
    this.userName,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final String appointmentId;
  final String peerName;
  final String? userId;
  final String? userName;

  static const int appID = 2014896243;
  static const String appSign =
      'ff75d9c49967c0a634b277d4769b02bf824b5fa11d24dbca09aa47acd16dd719';

  @override
  State<VideoCallScreen> createState() => _VideoCallScreenState();
}

class _VideoCallScreenState extends State<VideoCallScreen> {
  bool _loading = true;
  String? _error;
  String? _callId;
  String? _resolvedUserId;
  String? _resolvedUserName;

  @override
  void initState() {
    super.initState();
    _initCall();
  }

  Future<void> _initCall() async {
    try {
      // Backend validates that the appointment is confirmed and current time is within join window
      await widget.api.post(
        'appointments/${widget.appointmentId}/video-session',
        token: widget.token,
      );

      // Clean the appointment ID to form a valid alphanumeric callID
      final cleanCallId = widget.appointmentId.replaceAll(RegExp(r'[^a-zA-Z0-9_]'), '');

      // Derive or fallback user identification
      final userId = widget.userId?.replaceAll(RegExp(r'[^a-zA-Z0-9_]'), '') ??
          'user_${DateTime.now().millisecondsSinceEpoch % 100000}';
      final userName = widget.userName ?? 'User';

      if (mounted) {
        setState(() {
          _callId = cleanCallId;
          _resolvedUserId = userId;
          _resolvedUserName = userName;
          _loading = false;
        });
      }
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          _error = error.message;
          _loading = false;
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() {
          _error = 'Could not start the video call. Check your connection and try again.';
          _loading = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) {
      return Scaffold(
        backgroundColor: const Color(0xff10212b),
        appBar: AppBar(
          backgroundColor: const Color(0xff10212b),
          foregroundColor: Colors.white,
          title: Text(widget.peerName),
        ),
        body: const Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              CircularProgressIndicator(color: Colors.white),
              SizedBox(height: 16),
              Text(
                'Connecting to visit room…',
                style: TextStyle(color: Colors.white70),
              ),
            ],
          ),
        ),
      );
    }

    if (_error != null) {
      return Scaffold(
        backgroundColor: const Color(0xff10212b),
        appBar: AppBar(
          backgroundColor: const Color(0xff10212b),
          foregroundColor: Colors.white,
          title: Text(widget.peerName),
        ),
        body: Center(
          child: Padding(
            padding: const EdgeInsets.all(24.0),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(
                  Icons.videocam_off_outlined,
                  size: 64,
                  color: Colors.white54,
                ),
                const SizedBox(height: 16),
                Text(
                  _error!,
                  textAlign: TextAlign.center,
                  style: const TextStyle(color: Colors.white, fontSize: 16),
                ),
                const SizedBox(height: 24),
                FilledButton.tonal(
                  onPressed: () => Navigator.of(context).pop(),
                  child: const Text('Go back'),
                ),
              ],
            ),
          ),
        ),
      );
    }

    return SafeArea(
      child: ZegoUIKitPrebuiltCall(
        appID: VideoCallScreen.appID,
        appSign: VideoCallScreen.appSign,
        userID: _resolvedUserId!,
        userName: _resolvedUserName!,
        callID: _callId!,
        config: ZegoUIKitPrebuiltCallConfig.oneOnOneVideoCall()
          ..topMenuBar.title = widget.peerName
          ..onHangUp = () => Navigator.of(context).pop(),
      ),
    );
  }
}
