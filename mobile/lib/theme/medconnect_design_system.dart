import 'package:flutter/material.dart';

/// Shared visual tokens for the patient and clinician experience.
abstract final class MedConnectTokens {
  static const brand = Color(0xff087e78);
  static const brandDeep = Color(0xff075e5a);
  static const accentBlue = Color(0xff3976a8);
  static const success = Color(0xff227653);
  static const warning = Color(0xff9b6416);
  static const error = Color(0xffb54745);
  static const ink = Color(0xff173b52);
  static const muted = Color(0xff526970);
  static const outline = Color(0xffdce7e9);
  static const canvas = Color(0xffedf4f5);
  static const surface = Color(0xfff8fbfc);
  static const darkCanvas = Color(0xff0b1e28);
  static const darkSurface = Color(0xff142834);
  static const videoBackground = Color(0xff10212b);
  static const videoSurface = Color(0xff243a45);
  static const radiusSmall = 12.0;
  static const radiusMedium = 18.0;
  static const radiusLarge = 24.0;
  static const radiusHero = 30.0;
  static const blurSoft = 14.0;
  static const blurStrong = 22.0;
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
  static const shadow = Color(0x17173b52);

  static const fast = Duration(milliseconds: 150);
  static const normal = Duration(milliseconds: 300);
  static const slow = Duration(milliseconds: 500);
  static const backgroundDrift = Duration(seconds: 28);
  static const easeOut = Curves.easeOutCubic;
  static const easeInOut = Curves.easeInOutCubic;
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
        fontSize: 25,
        height: 1.15,
        fontWeight: FontWeight.w800,
        letterSpacing: -.55,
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
      fillColor: isDark ? const Color(0xff1b3441) : const Color(0xdfffffff),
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
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(MedConnectTokens.radiusMedium),
        ),
        textStyle: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
      ),
    ),
    chipTheme: ChipThemeData(
      backgroundColor: isDark
          ? const Color(0xff1b3441)
          : const Color(0xffe6f4f2),
      selectedColor: scheme.primary.withValues(alpha: .16),
      disabledColor: outline.withValues(alpha: .35),
      side: BorderSide(color: outline.withValues(alpha: .7)),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(MedConnectTokens.radiusMedium),
      ),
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
        TargetPlatform.android: FadeUpwardsPageTransitionsBuilder(),
        TargetPlatform.iOS: FadeUpwardsPageTransitionsBuilder(),
        TargetPlatform.macOS: FadeUpwardsPageTransitionsBuilder(),
        TargetPlatform.windows: FadeUpwardsPageTransitionsBuilder(),
        TargetPlatform.linux: FadeUpwardsPageTransitionsBuilder(),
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

OutlineInputBorder _inputBorder(Color color, {double width = 1}) =>
    OutlineInputBorder(
      borderRadius: BorderRadius.circular(MedConnectTokens.radiusMedium),
      borderSide: BorderSide(color: color, width: width),
    );
