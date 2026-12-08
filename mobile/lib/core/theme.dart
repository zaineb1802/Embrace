import 'package:material_ui/material_ui.dart';

/// Colours carried over from the MVP design tokens (design/figma-tokens.json).
class EmbraceColors {
  static const primary = Color(0xFF4F7CAC);
  static const primaryDark = Color(0xFF2F5A87);
  static const calm = Color(0xFFBDE7D9);
  static const warm = Color(0xFFFFE08A);
  static const background = Color(0xFFF7F5F0);
  static const surface = Colors.white;
  static const ink = Color(0xFF243447);
  static const danger = Color(0xFFB3261E);
  static const dangerSoft = Color(0xFFFDE7E4);
  static const lowStimBackground = Color(0xFFF2F2F2);
}

ThemeData buildTheme({required bool lowStimulation, required bool largeText}) {
  final scheme = ColorScheme.fromSeed(
    seedColor: lowStimulation ? const Color(0xFF7A8794) : EmbraceColors.primary,
    surface: lowStimulation ? EmbraceColors.lowStimBackground : EmbraceColors.surface,
    brightness: Brightness.light,
  ).copyWith(error: EmbraceColors.danger);
  final base = ThemeData(colorScheme: scheme, useMaterial3: true);
  return base.copyWith(
    scaffoldBackgroundColor: lowStimulation ? EmbraceColors.lowStimBackground : EmbraceColors.background,
    textTheme: base.textTheme.apply(bodyColor: EmbraceColors.ink, displayColor: EmbraceColors.ink),
    visualDensity: VisualDensity.standard,
    // Large tap targets on phones and desktops alike (WCAG target size >= 44px).
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(minimumSize: const Size(64, 52), textStyle: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600)),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(style: OutlinedButton.styleFrom(minimumSize: const Size(64, 48))),
    inputDecorationTheme: const InputDecorationTheme(border: OutlineInputBorder(), filled: true),
    cardTheme: CardThemeData(elevation: lowStimulation ? 0 : 1, margin: EdgeInsets.zero),
  );
}
