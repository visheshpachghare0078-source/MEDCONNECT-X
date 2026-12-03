import 'package:flutter/material.dart';

/// Shared visual tokens for the patient and clinician experience.
abstract final class MedConnectTokens {
  static const brand = Color(0xff0a8f87);
  static const brandDeep = Color(0xff056b67);
  static const accentBlue = Color(0xff4b82b8);
  static const success = Color(0xff227653);
  static const warning = Color(0xff9b6416);
  static const error = Color(0xffb54745);
  static const ink = Color(0xff173b52);
  static const muted = Color(0xff526970);
  static const outline = Color(0xffdce7e9);
  static const canvas = Color(0xffeaf3f7);
  static const surface = Color(0xfff8fcff);
  static const darkCanvas = Color(0xff081923);
  static const darkSurface = Color(0xff122a38);
  static const videoBackground = Color(0xff10212b);
  static const videoSurface = Color(0xff243a45);
  static const radiusSmall = 12.0;
  static const radiusMedium = 20.0;
  static const radiusLarge = 28.0;
  static const radiusHero = 34.0;
  static const blurSoft = 18.0;
  static const blurStrong = 28.0;
  static const blurList = 0.0;
  static const space1 = 4.0;
  static const space2 = 8.0;
  static const space3 = 12.0;
  static const space4 = 16.0;
  static const space5 = 20.0;
  static const space6 = 24.0;
  static const space7 = 32.0;
  static const touchTarget = 48.0;
  static const elevationCard = 18.0;
  static const elevationRaised = 26.0;
  static const shadow = Color(0x26173b52);

  static const fast = Duration(milliseconds: 160);
  static const normal = Duration(milliseconds: 340);
  static const slow = Duration(milliseconds: 560);
  static const shimmerDuration = Duration(milliseconds: 1400);
  static const backgroundDrift = Duration(seconds: 26);
  static const easeOut = Curves.easeOutCubic;
  static const easeInOut = Curves.easeInOutCubic;
  static const appleSpring = Cubic(0.22, 1.0, 0.36, 1.0);
  static const appleBounce = Cubic(0.34, 1.56, 0.64, 1.0);
}

ThemeData buildMedConnectTheme({required Brightness brightness}) {
  final isDark = brightness == Brightness.dark;
  final ink = isDark ? const Color(0xffe8f1f3) : MedConnectTokens.ink;
  final muted = isDark ? const Color(0xffb1c5ca) : MedConnectTokens.muted;
  final outline = isDark ? const Color(0xff47616c) : MedConnectTokens.outline;
  final surface = isDark
      ? MedConnectTokens.darkSurface
      : MedConnectTokens.surface;
  final scheme =
      ColorScheme.fromSeed(
        seedColor: MedConnectTokens.brand,
        brightness: brightness,
        surface: surface,
      ).copyWith(
        primary: isDark ? const Color(0xff69c9bf) : MedConnectTokens.brand,
        onPrimary: isDark ? const Color(0xff052f2d) : Colors.white,
        secondary: isDark ? const Color(0xffb4cbd5) : MedConnectTokens.ink,
        onSecondary: isDark ? const Color(0xff10232b) : Colors.white,
        onSurface: ink,
        outline: outline,
        error: MedConnectTokens.error,
      );
  return ThemeData(
    colorScheme: scheme,
    useMaterial3: true,
    scaffoldBackgroundColor: Colors.transparent,
    textTheme: TextTheme(
      headlineSmall: TextStyle(
        color: ink,
        fontSize: 27,
        height: 1.12,
        fontWeight: FontWeight.w800,
        letterSpacing: -.75,
      ),
      titleLarge: TextStyle(
        color: ink,
        fontSize: 21,
        height: 1.2,
        fontWeight: FontWeight.w800,
        letterSpacing: -.35,
      ),
      titleMedium: TextStyle(
        color: ink,
        fontSize: 16,
        fontWeight: FontWeight.w700,
      ),
      titleSmall: TextStyle(
        color: ink,
        fontSize: 14,
        fontWeight: FontWeight.w700,
      ),
      bodyLarge: TextStyle(color: ink, height: 1.4),
      bodyMedium: TextStyle(color: ink, height: 1.35),
      bodySmall: TextStyle(color: muted, height: 1.35),
      labelLarge: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
    ),
    appBarTheme: AppBarTheme(
      backgroundColor: Colors.transparent,
      foregroundColor: ink,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      scrolledUnderElevation: 0,
      toolbarHeight: 68,
    ),
    cardTheme: CardThemeData(
      color: isDark ? const Color(0xdd142834) : const Color(0xeefbffff),
      elevation: 0,
      shadowColor: MedConnectTokens.shadow,
      margin: EdgeInsets.zero,
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(MedConnectTokens.radiusLarge),
        side: BorderSide(color: outline.withValues(alpha: .65)),
      ),
    ),
    dialogTheme: DialogThemeData(
      backgroundColor: surface,
      surfaceTintColor: Colors.transparent,
      elevation: 10,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(MedConnectTokens.radiusHero),
        side: BorderSide(color: outline.withValues(alpha: .55)),
      ),
      titleTextStyle: TextStyle(
        color: ink,
        fontSize: 20,
        fontWeight: FontWeight.w700,
      ),
      contentTextStyle: TextStyle(color: ink, height: 1.4),
    ),
    datePickerTheme: DatePickerThemeData(
      backgroundColor: surface,
      surfaceTintColor: Colors.transparent,
      headerBackgroundColor: scheme.primary,
      headerForegroundColor: scheme.onPrimary,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(MedConnectTokens.radiusHero),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: isDark ? const Color(0xff173746) : const Color(0xbfffffff),
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 15),
      labelStyle: TextStyle(color: muted),
      hintStyle: TextStyle(color: muted),
      prefixIconColor: muted,
      suffixIconColor: muted,
      border: _inputBorder(outline),
      enabledBorder: _inputBorder(outline),
      focusedBorder: _inputBorder(scheme.primary, width: 1.7),
      errorBorder: _inputBorder(scheme.error),
      focusedErrorBorder: _inputBorder(scheme.error, width: 1.7),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size(48, 52),
        shape: const StadiumBorder(),
        textStyle: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
        animationDuration: MedConnectTokens.fast,
        elevation: 1,
        overlayColor: scheme.onPrimary.withValues(alpha: .12),
      ),
    ),
    chipTheme: ChipThemeData(
      backgroundColor: isDark
          ? const Color(0xff1b3441)
          : const Color(0xffe6f4f2),
      selectedColor: scheme.primary.withValues(alpha: .16),
      disabledColor: outline.withValues(alpha: .35),
      side: BorderSide(color: outline.withValues(alpha: .7)),
      shape: const StadiumBorder(),
      labelStyle: TextStyle(
        color: ink,
        fontSize: 12,
        fontWeight: FontWeight.w700,
      ),
      secondaryLabelStyle: TextStyle(color: muted),
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 8),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size(48, 48),
        foregroundColor: ink,
        animationDuration: MedConnectTokens.fast,
        overlayColor: scheme.primary.withValues(alpha: .10),
        side: BorderSide(color: outline),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(MedConnectTokens.radiusMedium),
        ),
        textStyle: const TextStyle(fontWeight: FontWeight.w700),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: scheme.primary,
        minimumSize: const Size(48, 48),
        animationDuration: MedConnectTokens.fast,
        overlayColor: scheme.primary.withValues(alpha: .08),
      ),
    ),
    tabBarTheme: TabBarThemeData(
      labelColor: scheme.primary,
      unselectedLabelColor: muted,
      dividerColor: Colors.transparent,
      indicator: BoxDecoration(
        color: scheme.primary.withValues(alpha: .12),
        borderRadius: BorderRadius.circular(MedConnectTokens.radiusSmall),
      ),
      labelStyle: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12),
      unselectedLabelStyle: const TextStyle(
        fontWeight: FontWeight.w600,
        fontSize: 12,
      ),
    ),
    pageTransitionsTheme: const PageTransitionsTheme(
      builders: {
        TargetPlatform.android: MedConnectPageTransitionsBuilder(),
        TargetPlatform.iOS: MedConnectPageTransitionsBuilder(),
        TargetPlatform.macOS: MedConnectPageTransitionsBuilder(),
        TargetPlatform.windows: MedConnectPageTransitionsBuilder(),
        TargetPlatform.linux: MedConnectPageTransitionsBuilder(),
      },
    ),
    snackBarTheme: SnackBarThemeData(
      behavior: SnackBarBehavior.floating,
      backgroundColor: isDark ? const Color(0xffe5f1f1) : MedConnectTokens.ink,
      contentTextStyle: TextStyle(
        color: isDark ? MedConnectTokens.ink : Colors.white,
      ),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(MedConnectTokens.radiusMedium),
      ),
    ),
  );
}

/// Apple-inspired fluid push, scale, and fade for route changes; accessibility
/// motion preferences return the new screen immediately.
class MedConnectPageTransitionsBuilder extends PageTransitionsBuilder {
  const MedConnectPageTransitionsBuilder();

  @override
  Widget buildTransitions<T>(
    PageRoute<T> route,
    BuildContext context,
    Animation<double> animation,
    Animation<double> secondaryAnimation,
    Widget child,
  ) {
    if (MediaQuery.disableAnimationsOf(context)) return child;

    final progress = CurvedAnimation(
      parent: animation,
      curve: MedConnectTokens.appleSpring,
      reverseCurve: Curves.easeInCubic,
    );
    final offset = Tween<Offset>(
      begin: const Offset(.055, 0),
      end: Offset.zero,
    ).animate(progress);
    final scale = Tween<double>(begin: .982, end: 1.0).animate(progress);

    return FadeTransition(
      opacity: progress,
      child: SlideTransition(
        position: offset,
        child: ScaleTransition(scale: scale, child: child),
      ),
    );
  }
}

OutlineInputBorder _inputBorder(Color color, {double width = 1}) =>
    OutlineInputBorder(
      borderRadius: BorderRadius.circular(MedConnectTokens.radiusMedium),
      borderSide: BorderSide(color: color, width: width),
    );
