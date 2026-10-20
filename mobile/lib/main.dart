import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:dio/dio.dart';
import 'package:file_picker/file_picker.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import 'firebase_options.dart';
import 'screens/video_call_screen.dart';
import 'services/firebase_messaging_service.dart';
import 'services/medconnect_api.dart';

part 'app/app_widget.dart';
part 'features/auth/auth_screen.dart';
part 'features/patient/patient_dashboard.dart';
part 'features/doctor/doctor_dashboard.dart';
part 'features/records/doctor_records_screen.dart';
part 'features/prescriptions/doctor_prescriptions_screen.dart';
part 'features/chat/chat_screen.dart';
part 'widgets/shared_widgets.dart';
part 'widgets/medical_record_card.dart';
part 'widgets/prescription_card.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp(options: DefaultFirebaseOptions.currentPlatform);
  runApp(const MedConnectApp());
}
