import 'package:flutter/material.dart';

/// Colours taken from the iSENS logo (indigo -> blue -> teal).
class Brand {
  static const indigo = Color(0xFF2B2E83);
  static const indigo50 = Color(0xFFEEF0FB);
  static const blue = Color(0xFF2A6FB0);
  static const teal = Color(0xFF2AA8A0);
  static const teal50 = Color(0xFFE6F6F4);
  static const ink = Color(0xFF1C1F45);
  static const muted = Color(0xFF6B7090);
  static const line = Color(0xFFE4E7F2);
  static const bg = Color(0xFFF4F6FB);
  static const red = Color(0xFFD64545);
  static const amber = Color(0xFFD98A1C);
  static const green = Color(0xFF1B9A6F);
  static const violet = Color(0xFF7650C9);

  static const gradient = LinearGradient(
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
    colors: [indigo, blue, teal],
  );

  static ThemeData theme() {
    final scheme = ColorScheme.fromSeed(seedColor: indigo, primary: indigo, secondary: teal, surface: Colors.white);
    return ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      scaffoldBackgroundColor: bg,
      appBarTheme: const AppBarTheme(backgroundColor: Colors.white, foregroundColor: ink, elevation: 0, centerTitle: false),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: Colors.white,
        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
        border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: line)),
        enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: line)),
        focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: teal, width: 2)),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: indigo,
          minimumSize: const Size.fromHeight(54),
          textStyle: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          minimumSize: const Size.fromHeight(50),
          foregroundColor: indigo,
          side: const BorderSide(color: line),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
        ),
      ),
      cardTheme: CardThemeData(
        color: Colors.white,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16), side: const BorderSide(color: line)),
      ),
    );
  }
}

const statusLabels = {
  'registered': 'Registered',
  'inside': 'Inside · Waiting',
  'docking': 'At Dock',
  'docked': 'Dock Done',
  'exited': 'Exited',
  'cancelled': 'Cancelled',
  'expired': 'Expired',
};

Color statusColor(String s) {
  switch (s) {
    case 'registered':
      return Brand.blue;
    case 'inside':
      return Brand.amber;
    case 'docking':
      return Brand.teal;
    case 'docked':
      return Brand.violet;
    case 'exited':
      return Brand.green;
    case 'expired':
      return Brand.red;
    default:
      return Brand.muted;
  }
}

String fmtTime(String? iso) {
  if (iso == null || iso.isEmpty) return '—';
  final d = DateTime.tryParse(iso);
  if (d == null) return '—';
  final l = d.toLocal();
  final h = l.hour % 12 == 0 ? 12 : l.hour % 12;
  final m = l.minute.toString().padLeft(2, '0');
  return '$h:$m ${l.hour < 12 ? 'AM' : 'PM'}';
}

String fmtMin(dynamic m) {
  if (m == null) return '—';
  final v = (m as num).round();
  if (v < 60) return '$v min';
  final h = v ~/ 60;
  final r = v % 60;
  return r == 0 ? '$h h' : '$h h $r m';
}
