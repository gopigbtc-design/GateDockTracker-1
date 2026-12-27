import 'dart:async';

import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../api.dart';
import '../scanner.dart';
import '../theme.dart';
import '../widgets.dart';
import 'setup_screen.dart';

class SettingsScreen extends StatefulWidget {
  final Future<void> Function({bool expired}) onSignOut;
  const SettingsScreen({super.key, required this.onSignOut});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  final _action = TextEditingController();
  final _extra = TextEditingController();
  final _test = TextEditingController();
  bool _soft = false;
  String _last = '';
  StreamSubscription<String>? _sub;

  @override
  void initState() {
    super.initState();
    SharedPreferences.getInstance().then((p) {
      setState(() {
        _soft = p.getBool('soft_keyboard') ?? false;
        _action.text = p.getString('scan_action') ?? '';
        _extra.text = p.getString('scan_extra') ?? '';
      });
    });
    _sub = ScannerService.instance.scans.listen((v) {
      if (mounted) setState(() => _last = v);
    });
  }

  @override
  void dispose() {
    _sub?.cancel();
    _action.dispose();
    _extra.dispose();
    _test.dispose();
    super.dispose();
  }

  Future<void> _saveScanner() async {
    final p = await SharedPreferences.getInstance();
    await p.setString('scan_action', _action.text.trim());
    await p.setString('scan_extra', _extra.text.trim());
    await ScannerService.instance.applyCustom();
    if (mounted) showMessage(context, 'Scanner settings saved');
  }

  @override
  Widget build(BuildContext context) {
    final u = Api.instance.user ?? const {};
    return Scaffold(
      appBar: AppBar(title: const Text('Settings')),
      body: ListView(
        padding: const EdgeInsets.all(14),
        children: [
          Card(
            child: Column(children: [
              ListTile(
                leading: const CircleAvatar(backgroundColor: Brand.indigo, child: Icon(Icons.person, color: Colors.white)),
                title: Text('${u['full_name'] ?? ''}', style: const TextStyle(fontWeight: FontWeight.w600)),
                subtitle: Text('@${u['username'] ?? ''} · ${u['role'] ?? ''}'),
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.dns_outlined),
                title: const Text('Server'),
                subtitle: Text(Api.instance.baseUrl),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const SetupScreen())),
              ),
            ]),
          ),
          const SizedBox(height: 14),
          const Text('Scanner', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
          const SizedBox(height: 8),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                const Text(
                    'The app works with the POS scan engine in keyboard mode and in broadcast mode '
                    '(Sunmi, Urovo, iData, Newland, Honeywell, Zebra DataWedge and similar). '
                    'If your device uses another broadcast, enter its action and extra key below.',
                    style: TextStyle(color: Brand.muted, fontSize: 13)),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  value: _soft,
                  title: const Text('Show on-screen keyboard in the code box'),
                  subtitle: const Text('Off = use the scan key and the on-screen keypad'),
                  onChanged: (v) async {
                    final p = await SharedPreferences.getInstance();
                    await p.setBool('soft_keyboard', v);
                    setState(() => _soft = v);
                  },
                ),
                TextField(controller: _action, decoration: const InputDecoration(labelText: 'Broadcast action (optional)')),
                const SizedBox(height: 10),
                TextField(controller: _extra, decoration: const InputDecoration(labelText: 'Data extra key (optional)')),
                const SizedBox(height: 10),
                OutlinedButton(onPressed: _saveScanner, child: const Text('Save scanner settings')),
                const SizedBox(height: 14),
                const Text('Test: press the scan key and scan any QR code.', style: TextStyle(color: Brand.muted)),
                const SizedBox(height: 6),
                TextField(controller: _test, decoration: const InputDecoration(labelText: 'Keyboard-mode test field')),
                const SizedBox(height: 6),
                Text(_last.isEmpty ? 'Broadcast received: —' : 'Broadcast received: $_last'),
              ]),
            ),
          ),
          const SizedBox(height: 14),
          OutlinedButton.icon(
            key: const Key('sign_out'),
            style: OutlinedButton.styleFrom(foregroundColor: Brand.red),
            onPressed: () => widget.onSignOut(),
            icon: const Icon(Icons.logout),
            label: const Text('Sign out'),
          ),
          const SizedBox(height: 20),
          Center(child: Image.asset('assets/icon/isens_logo.png', height: 28)),
          const SizedBox(height: 6),
          Text('Gate & Dock v1.0.0 · © ${DateTime.now().year} GB TECH CORP',
              textAlign: TextAlign.center, style: const TextStyle(color: Brand.muted, fontSize: 12)),
        ],
      ),
    );
  }
}
