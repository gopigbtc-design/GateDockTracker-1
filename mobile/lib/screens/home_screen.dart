import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../api.dart';
import '../scanner.dart';
import '../theme.dart';
import '../widgets.dart';
import 'login_screen.dart';
import 'result_screen.dart';
import 'settings_screen.dart';

/// Main working screen for security (gate entry) and dock staff (dock start / end / gate exit).
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final _code = TextEditingController();
  final _focus = FocusNode();
  StreamSubscription<String>? _scanSub;
  Timer? _refresh;
  Map<String, dynamic>? _today;
  List<Map<String, dynamic>> _docks = [];
  int? _dockId;
  bool _busy = false;
  bool _active = true;
  bool _softKeyboard = false;
  String? _error;

  Map<String, dynamic> get user => Api.instance.user ?? const {};
  String get role => (user['role'] ?? '') as String;
  bool get isSecurity => role == 'security';

  @override
  void initState() {
    super.initState();
    _init();
    _scanSub = ScannerService.instance.scans.listen((raw) {
      if (_active && !_busy) _handleScan(raw);
    });
    _refresh = Timer.periodic(const Duration(seconds: 30), (_) => _loadToday());
  }

  Future<void> _init() async {
    final p = await SharedPreferences.getInstance();
    _softKeyboard = p.getBool('soft_keyboard') ?? false;
    final saved = p.getInt('dock_id');
    _dockId = saved ?? (user['default_dock_id'] as int?);
    await _loadToday();
    if (!isSecurity) await _loadDocks();
    if (mounted) setState(() {});
    _focus.requestFocus();
  }

  @override
  void dispose() {
    _scanSub?.cancel();
    _refresh?.cancel();
    _code.dispose();
    _focus.dispose();
    super.dispose();
  }

  Future<void> _loadToday() async {
    try {
      final t = await Api.instance.today();
      if (mounted) setState(() => _today = t);
    } on ApiException catch (e) {
      if (e.status == 401) _signOut(expired: true);
    } catch (_) {}
  }

  Future<void> _loadDocks() async {
    try {
      final d = await Api.instance.docks();
      if (mounted) setState(() => _docks = d);
    } catch (_) {}
  }

  void _onKey(String k) {
    HapticFeedback.selectionClick();
    final cur = _code.text;
    if (k == '<') {
      _code.text = cur.isEmpty ? '' : cur.substring(0, cur.length - 1);
    } else if (k == 'C') {
      _code.clear();
      setState(() => _error = null);
    } else {
      final next = (cur + k);
      _code.text = next.length > 4 ? next.substring(next.length - 4) : next;
      if (_code.text.length == 4) _lookup(_code.text);
    }
  }

  void _handleScan(String raw) {
    final c = ScannerService.extractCode(raw);
    if (c == null) {
      _fail('Scanned code is not a gate pass.');
      return;
    }
    _code.text = c;
    _lookup(c);
  }

  void _fail(String msg) {
    HapticFeedback.heavyImpact();
    SystemSound.play(SystemSoundType.alert);
    setState(() => _error = msg);
  }

  Future<void> _lookup(String raw) async {
    final code = ScannerService.extractCode(raw);
    if (code == null) {
      _fail('Enter the 4-digit gate code.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final r = await Api.instance.lookup(code);
      HapticFeedback.mediumImpact();
      _active = false;
      if (!mounted) return;
      await Navigator.of(context).push(MaterialPageRoute(
        builder: (_) => ResultScreen(result: r, docks: _docks, dockId: _dockId, onDockChanged: _setDock),
      ));
      _active = true;
      _code.clear();
      _loadToday();
      if (!isSecurity) _loadDocks();
      _focus.requestFocus();
    } on ApiException catch (e) {
      if (e.status == 401) {
        _signOut(expired: true);
        return;
      }
      _code.clear();
      _fail(e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _setDock(int? id) async {
    final p = await SharedPreferences.getInstance();
    if (id == null) {
      await p.remove('dock_id');
    } else {
      await p.setInt('dock_id', id);
    }
    setState(() => _dockId = id);
  }

  Future<void> _signOut({bool expired = false}) async {
    await Api.instance.clearSession();
    if (!mounted) return;
    Navigator.of(context).pushAndRemoveUntil(MaterialPageRoute(builder: (_) => const LoginScreen()), (_) => false);
    if (expired) showMessage(context, 'Session expired. Please sign in again.');
  }

  String _dockLabel() {
    for (final d in _docks) {
      if (d['id'] == _dockId) return '${d['code']} · ${d['name']}';
    }
    return 'Not selected';
  }

  Future<void> _pickDock() async {
    final picked = await showModalBottomSheet<int>(
      context: context,
      showDragHandle: true,
      builder: (ctx) => SafeArea(
        child: ListView(
          shrinkWrap: true,
          children: [
            const Padding(
                padding: EdgeInsets.fromLTRB(20, 0, 20, 8),
                child: Text('My dock station', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700))),
            for (final d in _docks)
              ListTile(
                leading: Icon(Icons.warehouse_outlined, color: d['id'] == _dockId ? Brand.teal : Brand.muted),
                title: Text('${d['code']} · ${d['name']}'),
                subtitle: Text(d['occupied_by'] == null ? 'Free' : 'Occupied by ${d['occupied_by']}'),
                trailing: d['id'] == _dockId ? const Icon(Icons.check, color: Brand.teal) : null,
                onTap: () => Navigator.pop(ctx, d['id'] as int),
              ),
          ],
        ),
      ),
    );
    if (picked != null) _setDock(picked);
    _focus.requestFocus();
  }

  @override
  Widget build(BuildContext context) {
    final Map<String, dynamic> today = _today ?? const <String, dynamic>{};
    final counts = (today['counts'] as Map?) ?? const {};
    final listKey = isSecurity ? 'done' : 'on_site';
    final list = (today[listKey] as List?) ?? const [];
    return Scaffold(
      appBar: AppBar(
        titleSpacing: 16,
        title: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(isSecurity ? 'Gate Entry' : 'Dock Station', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 19)),
          Text('${user['full_name'] ?? ''} · ${isSecurity ? 'Security' : role == 'dock' ? 'Dock staff' : role}',
              style: const TextStyle(fontSize: 12.5, color: Brand.muted)),
        ]),
        actions: [
          IconButton(tooltip: 'Refresh', onPressed: () {
            _loadToday();
            if (!isSecurity) _loadDocks();
          }, icon: const Icon(Icons.refresh)),
          IconButton(
            key: const Key('settings'),
            tooltip: 'Settings',
            icon: const Icon(Icons.settings_outlined),
            onPressed: () async {
              _active = false;
              await Navigator.of(context).push(MaterialPageRoute(builder: (_) => SettingsScreen(onSignOut: _signOut)));
              _active = true;
              final p = await SharedPreferences.getInstance();
              setState(() => _softKeyboard = p.getBool('soft_keyboard') ?? false);
              _focus.requestFocus();
            },
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          await _loadToday();
          if (!isSecurity) await _loadDocks();
        },
        child: ListView(
          padding: const EdgeInsets.all(14),
          children: [
            if (!isSecurity)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: Card(
                  child: ListTile(
                    key: const Key('my_dock'),
                    leading: const Icon(Icons.warehouse_outlined, color: Brand.indigo),
                    title: const Text('My dock station', style: TextStyle(fontSize: 13, color: Brand.muted)),
                    subtitle: Text(_dockLabel(), style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: Brand.ink)),
                    trailing: const Icon(Icons.expand_more),
                    onTap: _pickDock,
                  ),
                ),
              ),
            GradientHeader(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                const Row(children: [
                  Icon(Icons.qr_code_scanner, color: Colors.white),
                  SizedBox(width: 8),
                  Text('Scan QR or enter code', style: TextStyle(color: Colors.white, fontSize: 17, fontWeight: FontWeight.w600)),
                ]),
                const SizedBox(height: 4),
                const Text('Press the scan key and point at the driver\'s QR code.',
                    style: TextStyle(color: Colors.white70, fontSize: 12.5)),
                const SizedBox(height: 12),
                Row(children: [
                  Expanded(
                    child: TextField(
                      key: const Key('code_input'),
                      controller: _code,
                      focusNode: _focus,
                      autofocus: true,
                      keyboardType: _softKeyboard ? TextInputType.number : TextInputType.none,
                      textAlign: TextAlign.center,
                      style: const TextStyle(fontSize: 28, fontWeight: FontWeight.w700, letterSpacing: 10, color: Brand.indigo),
                      decoration: InputDecoration(
                        hintText: '• • • •',
                        hintStyle: const TextStyle(letterSpacing: 6, color: Color(0xFF9AA0BD)),
                        border: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: BorderSide.none),
                        enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: BorderSide.none),
                        focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: BorderSide.none),
                      ),
                      onChanged: (v) {
                        // keyboard-wedge scanners type the code; look it up once 4+ digits arrive
                        final c = ScannerService.extractCode(v);
                        if (v.length > 4 && c != null) _code.text = c;
                        if (c != null && !_busy && _code.text.length == 4) _lookup(c);
                      },
                      onSubmitted: (v) => _lookup(v),
                    ),
                  ),
                  const SizedBox(width: 10),
                  SizedBox(
                    height: 60,
                    child: FilledButton(
                      key: const Key('verify'),
                      style: FilledButton.styleFrom(
                          backgroundColor: Colors.white, foregroundColor: Brand.indigo, minimumSize: const Size(88, 60)),
                      onPressed: _busy ? null : () => _lookup(_code.text),
                      child: _busy
                          ? const SizedBox(width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2))
                          : const Text('Verify'),
                    ),
                  ),
                ]),
                const SizedBox(height: 12),
                Keypad(onKey: _onKey),
              ]),
            ),
            if (_error != null)
              Container(
                key: const Key('error'),
                margin: const EdgeInsets.only(top: 12),
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(color: const Color(0xFFFDEAEA), borderRadius: BorderRadius.circular(14)),
                child: Row(children: [
                  const Icon(Icons.cancel, color: Brand.red, size: 28),
                  const SizedBox(width: 10),
                  Expanded(
                      child: Text(_error!, style: const TextStyle(color: Color(0xFF9E2A2A), fontWeight: FontWeight.w600, fontSize: 15))),
                ]),
              ),
            const SizedBox(height: 14),
            Wrap(spacing: 8, runSpacing: 8, children: [
              for (final e in counts.entries)
                Chip(
                  label: Text('${e.key.toString().replaceAll('_', ' ')}: ${e.value}'),
                  backgroundColor: Brand.indigo50,
                  side: BorderSide.none,
                  labelStyle: const TextStyle(color: Brand.indigo, fontWeight: FontWeight.w500, fontSize: 12.5),
                ),
            ]),
            const SizedBox(height: 10),
            Text(isSecurity ? "Today's gate entries" : 'Vehicles on site',
                style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16, color: Brand.ink)),
            const SizedBox(height: 8),
            if (list.isEmpty)
              const Card(child: Padding(padding: EdgeInsets.all(20), child: Text('Nothing yet today.', style: TextStyle(color: Brand.muted))))
            else
              Card(
                child: Column(children: [
                  for (final raw in list)
                    _TripTile(Map<String, dynamic>.from(raw as Map), isSecurity: isSecurity, onTap: (t) => _lookup(t['code'] as String)),
                ]),
              ),
          ],
        ),
      ),
    );
  }
}

class _TripTile extends StatelessWidget {
  final Map<String, dynamic> t;
  final bool isSecurity;
  final void Function(Map<String, dynamic>) onTap;
  const _TripTile(this.t, {required this.isSecurity, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final dock = t['dock'] as Map?;
    return ListTile(
      onTap: () => onTap(t),
      title: Text(t['vehicle_no'] as String, style: const TextStyle(fontWeight: FontWeight.w700, letterSpacing: .3)),
      subtitle: Text(isSecurity
          ? '${t['driver_name']} · in ${fmtTime(t['gate_in_at'] as String?)}'
          : '${dock == null ? 'No dock' : dock['code']} · on site ${fmtMin(t['total_min'])}'),
      trailing: StatusChip(t['status'] as String),
    );
  }
}
