import 'package:flutter/material.dart';

/// Brand colours.
class Brand {
  Brand._();

  static const Color cream = Color(0xFFFAF9F5);
  static const Color ink = Color(0xFF1F1E1B);
  static const Color accent = Color(0xFF1E3A6E);
  static const Color highlight = Color(0xFFF7DC6B);

  /// A lighter accent for dark mode, where #1E3A6E on near-black would be too dim to read.
  static const Color accentOnDark = Color(0xFFA9C0F0);
  static const Color wrong = Color(0xFF9B2C2C);
  static const Color wrongOnDark = Color(0xFFF2A3A3);
  static const Color right = Color(0xFF1F6B3A);
  static const Color rightOnDark = Color(0xFF8AD7A4);
}

/// Smallest comfortable touch target (Material and Apple guidance: 48 dp).
const double kMinTarget = 48;

/// Animation length that respects the system "reduce motion" setting.
Duration motion(BuildContext context, [Duration normal = const Duration(milliseconds: 200)]) =>
    MediaQuery.of(context).disableAnimations ? Duration.zero : normal;

ThemeData buildTheme(Brightness brightness) {
  final dark = brightness == Brightness.dark;
  final scheme = ColorScheme.fromSeed(
    seedColor: Brand.accent,
    brightness: brightness,
  ).copyWith(
    primary: dark ? Brand.accentOnDark : Brand.accent,
    onPrimary: dark ? Brand.ink : Colors.white,
    surface: dark ? Brand.ink : Brand.cream,
    onSurface: dark ? Brand.cream : Brand.ink,
    tertiaryContainer: Brand.highlight,
    onTertiaryContainer: Brand.ink,
    error: dark ? Brand.wrongOnDark : Brand.wrong,
  );

  const minSize = Size(kMinTarget, kMinTarget);
  final shape = RoundedRectangleBorder(borderRadius: BorderRadius.circular(12));

  return ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    scaffoldBackgroundColor: scheme.surface,
    materialTapTargetSize: MaterialTapTargetSize.padded,
    visualDensity: VisualDensity.standard,
    appBarTheme: AppBarTheme(
      backgroundColor: scheme.surface,
      foregroundColor: scheme.onSurface,
      elevation: 0,
      scrolledUnderElevation: 0,
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(minimumSize: minSize, shape: shape),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(minimumSize: minSize, shape: shape),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(minimumSize: minSize),
    ),
    inputDecorationTheme: InputDecorationTheme(
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: scheme.surface,
      indicatorColor: Brand.highlight,
      iconTheme: WidgetStateProperty.resolveWith<IconThemeData?>(
        (Set<WidgetState> states) => IconThemeData(
          color: states.contains(WidgetState.selected)
              ? Brand.ink
              : scheme.onSurfaceVariant,
        ),
      ),
    ),
    navigationRailTheme: NavigationRailThemeData(
      backgroundColor: scheme.surface,
      indicatorColor: Brand.highlight,
      selectedIconTheme: const IconThemeData(color: Brand.ink),
    ),
  );
}
