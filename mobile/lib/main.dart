import 'package:flutter/foundation.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/material.dart';

import 'firebase_options.dart';
import 'app/app_widget.dart';

export 'app/app_widget.dart' show MedConnectApp;

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  if (!kIsWeb) {
    try {
      await Firebase.initializeApp(
        options: DefaultFirebaseOptions.currentPlatform,
      );
    } catch (_) {
      // Allow platforms without Firebase options (e.g., unconfigured iOS/macOS)
      // to launch cleanly without push notifications.
    }
  }
  runApp(const MedConnectApp());
}
