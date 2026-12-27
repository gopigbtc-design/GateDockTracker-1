import 'dart:async';

import 'package:flutter/services.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Receives barcode data from the POS device scan engine.
///
/// Two modes work at the same time:
///  * Keyboard (wedge) mode - the scan engine "types" the code into the focused input field.
///    This is handled by the scan input on the home screen.
///  * Broadcast (intent) mode - the scan engine sends an Android broadcast. The native side
///    (MainActivity.kt) listens to the common POS actions and an optional custom action.
class ScannerService {
  ScannerService._();
  static final ScannerService instance = ScannerService._();

  static const _events = EventChannel('gatedock/scanner');
  static const _config = MethodChannel('gatedock/scanner_config');
  final _controller = StreamController<String>.broadcast();
  StreamSubscription<dynamic>? _sub;

  Stream<String> get scans => _controller.stream;

  Future<void> start() async {
    await applyCustom();
    _sub ??= _events.receiveBroadcastStream().listen(
      (dynamic v) {
        if (v is String && v.trim().isNotEmpty) _controller.add(v.trim());
      },
      onError: (Object _) {},
    );
  }

  Future<void> applyCustom() async {
    final p = await SharedPreferences.getInstance();
    final action = p.getString('scan_action') ?? '';
    final extra = p.getString('scan_extra') ?? '';
    if (action.isEmpty || extra.isEmpty) return;
    try {
      await _config.invokeMethod('setCustom', {'action': action, 'extra': extra});
    } catch (_) {}
  }

  /// Extracts the 4-digit gate code from scanned text (the QR holds the code; extra characters are ignored).
  static String? extractCode(String raw) {
    final digits = raw.replaceAll(RegExp(r'\D'), '');
    if (digits.length < 4) return null;
    return digits.substring(digits.length - 4);
  }
}
