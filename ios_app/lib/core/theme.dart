// Thèmes : mêmes couleurs que la version PC (un seul accent, style « Mac »), appliqués à toute l'app.
import 'package:material_ui/material_ui.dart';

class Palette {
  final Color bg, panel, card, hover, accent, text, subtext, border;
  const Palette(this.bg, this.panel, this.card, this.hover, this.accent, this.text, this.subtext, this.border);

  bool get dark => bg.computeLuminance() < 0.4;
  Color get onAccent => accent.computeLuminance() > 0.55 ? Colors.black : Colors.white;

  Palette withAccent(Color a) => Palette(bg, panel, card, hover, a, text, subtext, border);
}

Color _c(int v) => Color(0xFF000000 | v);

const _presets = <String, List<int>>{
  // nom : fond, panneau, carte, survol, accent, texte, texte secondaire, bord
  'Aurore boréale': [0x050b16, 0x0b1626, 0x10203a, 0x17304f, 0x34f5c5, 0xe8fbff, 0x8fb3c9, 0x1c3550],
  'macOS Sombre': [0x1c1c1e, 0x28282b, 0x2c2c2e, 0x3a3a3c, 0xfa2d48, 0xf5f5f7, 0x98989d, 0x3a3a3c],
  'macOS Clair': [0xffffff, 0xf2f2f5, 0xf5f5f7, 0xe8e8ed, 0xfa2d48, 0x1d1d1f, 0x86868b, 0xd2d2d7],
  'macOS Bleu': [0x1e1e20, 0x2a2a2d, 0x2c2c2e, 0x3a3a3c, 0x0a84ff, 0xf5f5f7, 0x98989d, 0x3a3a3c],
  '4tafy': [0x0b0b10, 0x15151d, 0x1f1f2b, 0x2a2a3a, 0xa855f7, 0xffffff, 0xa7a7b3, 0x2e2e3e],
  'Spotify Classic': [0x000000, 0x121212, 0x1f1f1f, 0x2a2a2a, 0x1db954, 0xffffff, 0xb3b3b3, 0x2a2a2a],
  'Minuit': [0x070b14, 0x0f1626, 0x18223a, 0x22304f, 0x3b82f6, 0xe6edf7, 0x8fa0bd, 0x22304f],
  'Océan': [0x031a1f, 0x062a31, 0x0b3a43, 0x0f4b57, 0x22d3ee, 0xe0fbff, 0x8cc4cc, 0x11505c],
  'Coucher de soleil': [0x1a0b0b, 0x241010, 0x331716, 0x42201d, 0xfb923c, 0xfff4ec, 0xd0a594, 0x4a2622],
  'Dracula': [0x1e1f29, 0x282a36, 0x343746, 0x44475a, 0xff79c6, 0xf8f8f2, 0xa4a8c7, 0x44475a],
  'Matrix': [0x000000, 0x050f05, 0x0a1a0a, 0x0f2a0f, 0x00ff66, 0xc8ffd8, 0x5fae78, 0x0f3a1a],
  'Or & Noir': [0x0a0906, 0x14120c, 0x1f1b12, 0x2b2618, 0xeab308, 0xfff8e1, 0xb9ab83, 0x3a321c],
  'Sakura': [0xfff1f5, 0xffffff, 0xffe4ec, 0xffd6e3, 0xe8457a, 0x3a1f2b, 0x8a6574, 0xf6c6d6],
};

List<String> get presetNames => _presets.keys.toList();

Palette palette(String name, [String accentHex = '']) {
  final v = _presets[name] ?? _presets['Aurore boréale']!;
  var p = Palette(_c(v[0]), _c(v[1]), _c(v[2]), _c(v[3]), _c(v[4]), _c(v[5]), _c(v[6]), _c(v[7]));
  final a = int.tryParse(accentHex.replaceFirst('#', ''), radix: 16);
  if (a != null) p = p.withAccent(_c(a));
  return p;
}

ThemeData buildTheme(Palette p) {
  final scheme = ColorScheme(
    brightness: p.dark ? Brightness.dark : Brightness.light,
    primary: p.accent, onPrimary: p.onAccent, secondary: p.accent, onSecondary: p.onAccent,
    surface: p.bg, onSurface: p.text, error: const Color(0xFFFF453A), onError: Colors.white,
    surfaceContainerHighest: p.card, outline: p.border, outlineVariant: p.border,
  );
  final base = ThemeData(colorScheme: scheme, useMaterial3: true, scaffoldBackgroundColor: p.bg,
      splashFactory: InkSparkle.splashFactory);
  return base.copyWith(
    textTheme: base.textTheme.apply(bodyColor: p.text, displayColor: p.text),
    iconTheme: IconThemeData(color: p.text),
    dividerColor: p.border.withValues(alpha: 0.5),
    appBarTheme: AppBarTheme(backgroundColor: p.bg, foregroundColor: p.text, elevation: 0, scrolledUnderElevation: 0),
    sliderTheme: SliderThemeData(activeTrackColor: p.accent, inactiveTrackColor: p.text.withValues(alpha: 0.15),
        thumbColor: Colors.white, overlayColor: p.accent.withValues(alpha: 0.15), trackHeight: 3),
    bottomSheetTheme: BottomSheetThemeData(backgroundColor: p.panel, modalBackgroundColor: p.panel,
        shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(28)))),
    inputDecorationTheme: InputDecorationTheme(
      filled: true, fillColor: p.text.withValues(alpha: 0.07), isDense: true,
      hintStyle: TextStyle(color: p.subtext),
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(16), borderSide: BorderSide.none),
      contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
    ),
    snackBarTheme: SnackBarThemeData(backgroundColor: p.card, contentTextStyle: TextStyle(color: p.text),
        behavior: SnackBarBehavior.floating,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16))),
    switchTheme: SwitchThemeData(thumbColor: WidgetStatePropertyAll(Colors.white),
        trackOutlineColor: const WidgetStatePropertyAll(Colors.transparent),
        trackColor: WidgetStateProperty.resolveWith((s) =>
            s.contains(WidgetState.selected) ? p.accent : p.text.withValues(alpha: 0.2))),
  );
}
