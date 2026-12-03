import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:medconnect_mobile/theme/medconnect_design_system.dart';
import 'package:medconnect_mobile/widgets/glass_components.dart';
import 'package:medconnect_mobile/widgets/shared_widgets.dart';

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

  testWidgets('glass navigation keeps labels visible and uses one blur', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMedConnectTheme(brightness: Brightness.light),
        home: Scaffold(
          bottomNavigationBar: GlassBottomNav(
            destinations: const [
              NavigationDestination(
                icon: Icon(Icons.home_outlined),
                label: 'Home',
              ),
              NavigationDestination(
                icon: Icon(Icons.event_outlined),
                label: 'Visits',
              ),
            ],
            selectedIndex: 0,
            onDestinationSelected: (_) {},
          ),
        ),
      ),
    );

    expect(find.text('Home'), findsOneWidget);
    expect(find.text('Visits'), findsOneWidget);
    expect(find.byType(BackdropFilter), findsOneWidget);
  });

  testWidgets('glass navigation falls back to opaque under high contrast', (
    tester,
  ) async {
    await tester.pumpWidget(
      MediaQuery(
        data: const MediaQueryData(highContrast: true),
        child: MaterialApp(
          theme: buildMedConnectTheme(brightness: Brightness.dark),
          home: Scaffold(
            bottomNavigationBar: GlassBottomNav(
              destinations: const [
                NavigationDestination(
                  icon: Icon(Icons.home_outlined),
                  label: 'Home',
                ),
                NavigationDestination(
                  icon: Icon(Icons.event_outlined),
                  label: 'Visits',
                ),
              ],
              selectedIndex: 0,
              onDestinationSelected: (_) {},
            ),
          ),
        ),
      ),
    );

    expect(find.byType(BackdropFilter), findsNothing);
    expect(find.byType(NavigationBar), findsOneWidget);
  });

  testWidgets('shared glass sheet, tilt card and shimmer support both themes', (
    tester,
  ) async {
    for (final brightness in Brightness.values) {
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMedConnectTheme(brightness: brightness),
          home: const Scaffold(
            body: Column(
              children: [
                ShimmerSkeleton(width: 120),
                TiltCard(child: Text('Card')),
                GlassBottomSheet(child: Text('Sheet')),
              ],
            ),
          ),
        ),
      );
      await tester.pump(const Duration(milliseconds: 50));
      expect(find.text('Card'), findsOneWidget);
      expect(find.text('Sheet'), findsOneWidget);
      expect(tester.takeException(), isNull);
    }
  });

  testWidgets('entrance motion is skipped when motion is disabled', (
    tester,
  ) async {
    await tester.pumpWidget(
      MediaQuery(
        data: const MediaQueryData(disableAnimations: true),
        child: MaterialApp(
          home: const Scaffold(body: EntranceAnimation(child: Text('Ready'))),
        ),
      ),
    );

    final fade = tester.widget<FadeTransition>(
      find.descendant(
        of: find.byType(EntranceAnimation),
        matching: find.byType(FadeTransition),
      ),
    );
    expect(fade.opacity.value, 1);
  });

  testWidgets('floating dashboard tabs and app bar apply glass blur and fallback', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMedConnectTheme(brightness: Brightness.light),
        home: DefaultTabController(
          length: 2,
          child: Scaffold(
            appBar: DashboardAppBar(
              user: const {'id': 'u1', 'full_name': 'Alex Rivera'},
              onRefresh: () {},
              onSignOut: () {},
            ),
            body: WellnessBackdrop(
              child: Center(
                child: GlassButton(label: 'Continue', onPressed: () {}),
              ),
            ),
            bottomNavigationBar: const DashboardTabs(
              tabs: [
                Tab(icon: Icon(Icons.home_rounded), text: 'Home'),
                Tab(icon: Icon(Icons.event_rounded), text: 'Visits'),
              ],
            ),
          ),
        ),
      ),
    );

    expect(find.byType(BackdropFilter), findsNWidgets(2));
    expect(find.text('Continue'), findsOneWidget);

    await tester.pumpWidget(
      MediaQuery(
        data: const MediaQueryData(highContrast: true),
        child: MaterialApp(
          theme: buildMedConnectTheme(brightness: Brightness.dark),
          home: DefaultTabController(
            length: 2,
            child: Scaffold(
              appBar: DashboardAppBar(
                user: const {'id': 'u1', 'full_name': 'Alex Rivera'},
                onRefresh: () {},
                onSignOut: () {},
              ),
              bottomNavigationBar: const DashboardTabs(
                tabs: [
                  Tab(icon: Icon(Icons.home_rounded), text: 'Home'),
                  Tab(icon: Icon(Icons.event_rounded), text: 'Visits'),
                ],
              ),
            ),
          ),
        ),
      ),
    );

    expect(find.byType(BackdropFilter), findsNothing);
    expect(tester.takeException(), isNull);
  });
}
