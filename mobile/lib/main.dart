import 'package:flutter/material.dart';

void main() {
	runApp(const MedConnectApp());
}

class MedConnectApp extends StatelessWidget {
	const MedConnectApp({super.key});

	@override
	Widget build(BuildContext context) {
		return MaterialApp(
			title: 'MEDCONNECT X',
			theme: ThemeData(
				colorScheme: ColorScheme.fromSeed(seedColor: Colors.teal),
				useMaterial3: true,
			),
			home: const Scaffold(
				body: Center(
					child: Text('MEDCONNECT X'),
				),
			),
		);
	}
}