import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:medconnect_mobile/theme/medconnect_design_system.dart';
import 'package:medconnect_mobile/widgets/glass_components.dart';

void main() {
  testWidgets('glass surfaces skip blur in high-contrast mode', (tester) async {
    await tester.pumpWidget(
      MediaQuery(
        data: const MediaQueryData(highContrast: true),
        child: MaterialApp(
          theme: buildMedConnectTheme(brightness: Brightness.dark),
          home: Scaffold(
            appBar: const GlassAppBar(child: Text('Care')),
            body: const GlassCard(blur: true, child: Text('Clinical details')),
          ),
        ),
      ),
    );

    expect(find.text('Care'), findsOneWidget);
    expect(find.text('Clinical details'), findsOneWidget);
    expect(find.byType(BackdropFilter), findsNothing);
  });

  testWidgets('glass blur remains available in standard display mode', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMedConnectTheme(brightness: Brightness.light),
        home: Scaffold(
          appBar: const GlassAppBar(child: Text('Care')),
          body: const GlassCard(blur: true, child: Text('Clinical details')),
        ),
      ),
    );

    expect(find.byType(BackdropFilter), findsNWidgets(2));
  });
}
