import 'dart:typed_data';

import 'package:flutter/material.dart';

import '../api.dart';
import '../theme.dart';
import '../widgets.dart';
import 'home_screen.dart';
import 'setup_screen.dart';

/// Sign in for security and dock staff. Both roles use this same app; the screens shown
/// after sign-in depend on the user's role.
class LoginScreen extends StatefulWidget {
  final bool forcePasswordChange;
  const LoginScreen({super.key, this.forcePasswordChange = false});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _user = TextEditingController();
  final _pass = TextEditingController();
  bool _busy = false;
  bool _show = false;
  String? _error;
  Uint8List? _clientLogo;
  Map<String, dynamic>? _cfg;

  @override
  void initState() {
    super.initState();
    _loadBranding();
    if (widget.forcePasswordChange) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _changePassword(force: true));
    }
  }

  @override
  void dispose() {
    _user.dispose();
    _pass.dispose();
    super.dispose();
  }

  Future<void> _loadBranding() async {
    try {
      final cfg = await Api.instance.loadConfig();
      final logos = cfg['logos'] as Map?;
      final logo = logos == null ? null : await Api.instance.image(logos['client'] as String);
      if (!mounted) return;
      setState(() {
        _cfg = cfg;
        _clientLogo = logo;
      });
    } catch (_) {}
  }

  Future<void> _login() async {
    if (_user.text.trim().isEmpty || _pass.text.isEmpty) {
      setState(() => _error = 'Enter your username and password.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final r = await Api.instance.login(_user.text.trim(), _pass.text);
      final u = r['user'] as Map;
      if (u['must_change_password'] == true) {
        final ok = await _changePassword(force: true);
        if (!ok) return;
      }
      if (!mounted) return;
      Navigator.of(context).pushAndRemoveUntil(MaterialPageRoute(builder: (_) => const HomeScreen()), (_) => false);
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<bool> _changePassword({bool force = false}) async {
    final cur = TextEditingController(text: force ? _pass.text : '');
    final n1 = TextEditingController();
    final n2 = TextEditingController();
    String? err;
    final ok = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setD) => AlertDialog(
          title: const Text('Set a new password'),
          content: SingleChildScrollView(
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              const Text('For security, set your own password before you continue.', style: TextStyle(color: Brand.muted)),
              const SizedBox(height: 12),
              TextField(controller: cur, obscureText: true, decoration: const InputDecoration(labelText: 'Current password')),
              const SizedBox(height: 10),
              TextField(controller: n1, obscureText: true, decoration: const InputDecoration(labelText: 'New password')),
              const SizedBox(height: 10),
              TextField(controller: n2, obscureText: true, decoration: const InputDecoration(labelText: 'Confirm new password')),
              if (err != null) Padding(padding: const EdgeInsets.only(top: 10), child: Text(err!, style: const TextStyle(color: Brand.red))),
            ]),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
            FilledButton(
              style: FilledButton.styleFrom(minimumSize: const Size(110, 44)),
              onPressed: () async {
                if (n1.text != n2.text) {
                  setD(() => err = 'The new passwords do not match.');
                  return;
                }
                try {
                  await Api.instance.changePassword(cur.text, n1.text);
                  if (ctx.mounted) Navigator.pop(ctx, true);
                } on ApiException catch (e) {
                  setD(() => err = e.message);
                }
              },
              child: const Text('Save'),
            ),
          ],
        ),
      ),
    );
    if (ok != true) {
      await Api.instance.clearSession();
      if (mounted) setState(() => _error = 'Password change is required to continue.');
      return false;
    }
    if (force && widget.forcePasswordChange && mounted) {
      Navigator.of(context).pushAndRemoveUntil(MaterialPageRoute(builder: (_) => const HomeScreen()), (_) => false);
    }
    return true;
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(18),
          children: [
            Row(
              children: [
                Expanded(
                  child: Align(
                    alignment: Alignment.centerLeft,
                    child: _clientLogo != null
                        ? Image.memory(_clientLogo!, height: 34, fit: BoxFit.contain)
                        : const SizedBox(height: 34),
                  ),
                ),
                Image.asset('assets/icon/isens_logo.png', height: 30),
              ],
            ),
            const SizedBox(height: 22),
            GradientHeader(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                const Text('Gate & Dock', style: TextStyle(color: Colors.white, fontSize: 26, fontWeight: FontWeight.w700)),
                const SizedBox(height: 4),
                Text(
                  _cfg == null ? 'Security & Dock Station app' : '${_cfg!['company_name']} · ${_cfg!['plant_name']}',
                  style: const TextStyle(color: Colors.white70),
                ),
                const SizedBox(height: 14),
                const Wrap(spacing: 8, runSpacing: 8, children: [
                  _Pill(Icons.login, 'Gate entry'),
                  _Pill(Icons.play_circle_outline, 'Dock start'),
                  _Pill(Icons.stop_circle_outlined, 'Dock end'),
                  _Pill(Icons.logout, 'Gate exit'),
                ]),
              ]),
            ),
            const SizedBox(height: 24),
            const Text('Sign in', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700, color: Brand.ink)),
            const SizedBox(height: 14),
            TextField(
              key: const Key('username'),
              controller: _user,
              autocorrect: false,
              textInputAction: TextInputAction.next,
              decoration: const InputDecoration(labelText: 'Username', prefixIcon: Icon(Icons.person_outline)),
            ),
            const SizedBox(height: 12),
            TextField(
              key: const Key('password'),
              controller: _pass,
              obscureText: !_show,
              onSubmitted: (_) => _login(),
              decoration: InputDecoration(
                labelText: 'Password',
                prefixIcon: const Icon(Icons.lock_outline),
                suffixIcon: IconButton(
                  icon: Icon(_show ? Icons.visibility_off : Icons.visibility),
                  onPressed: () => setState(() => _show = !_show),
                ),
              ),
            ),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.only(top: 12),
                child: Text(_error!, style: const TextStyle(color: Brand.red, fontWeight: FontWeight.w500)),
              ),
            const SizedBox(height: 18),
            FilledButton.icon(
              key: const Key('login'),
              onPressed: _busy ? null : _login,
              icon: _busy
                  ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                  : const Icon(Icons.login),
              label: Text(_busy ? 'Signing in…' : 'Sign in'),
            ),
            const SizedBox(height: 18),
            Row(children: [
              const Icon(Icons.dns_outlined, size: 18, color: Brand.muted),
              const SizedBox(width: 8),
              Expanded(child: Text(Api.instance.baseUrl, style: const TextStyle(color: Brand.muted))),
              TextButton(
                key: const Key('change_server'),
                onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const SetupScreen())),
                child: const Text('Change server'),
              ),
            ]),
            const SizedBox(height: 18),
            Text('© ${DateTime.now().year} GB TECH CORP. All rights reserved.',
                textAlign: TextAlign.center, style: const TextStyle(color: Brand.muted, fontSize: 12)),
          ],
        ),
      ),
    );
  }
}

class _Pill extends StatelessWidget {
  final IconData icon;
  final String text;
  const _Pill(this.icon, this.text);

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(color: const Color(0x24FFFFFF), borderRadius: BorderRadius.circular(99)),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        Icon(icon, size: 15, color: Colors.white),
        const SizedBox(width: 6),
        Text(text, style: const TextStyle(color: Colors.white, fontSize: 12.5)),
      ]),
    );
  }
}
