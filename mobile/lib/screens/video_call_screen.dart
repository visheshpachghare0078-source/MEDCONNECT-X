import 'package:flutter/material.dart';
import 'package:zego_uikit_prebuilt_call/zego_uikit_prebuilt_call.dart';

import '../services/medconnect_api.dart';

class VideoCallScreen extends StatelessWidget {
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

  // ZEGOCLOUD production credentials
  static const int appID = 2014896243;
  static const String appSign =
      'ff75d9c49967c0a634b277d4769b02bf824b5fa11d24dbca09aa47acd16dd719';

  @override
  Widget build(BuildContext context) {
    // Generate clean alphanumeric user identifiers compliant with WebRTC signaling
    final sanitizedUserId = userId.isNotEmpty
        ? userId.replaceAll(RegExp(r'[^a-zA-Z0-9_]'), '_')
        : 'user_${appointmentId.hashCode.abs() % 10000}';
    final effectiveUserName = userName.isNotEmpty ? userName : 'Participant';
    final sanitizedCallId = appointmentId.replaceAll(RegExp(r'[^a-zA-Z0-9_]'), '_');

    final config = ZegoUIKitPrebuiltCallConfig.oneOnOneVideoCall();
    config.topMenuBar.title = 'Consultation with $peerName';

    return SafeArea(
      child: Scaffold(
        body: ZegoUIKitPrebuiltCall(
          appID: appID,
          appSign: appSign,
          userID: sanitizedUserId,
          userName: effectiveUserName,
          callID: sanitizedCallId,
          config: config,
        ),
      ),
    );
  }
}
