import 'package:flutter/material.dart';

import '../api.dart';
import '../theme.dart';
import '../widgets.dart';
import 'login_screen.dart';

/// First screen: enter the server URL (for example http://192.168.1.20:8090) and test it.
class SetupScreen extends StatefulWidget {
  const SetupScreen({super.key});

  @override
  State<SetupScreen> createState() => _SetupScreenState();
}

class _SetupScreenState extends State<SetupScreen> {
  final _url = TextEditingController(text: Api.instance.baseUrl);
  bool _busy = false;
  String? _error;
  Map<String, dynamic>? _found;
  String _pin = '';

  @override
  void dispose() {
    _url.dispose();
    super.dispose();
  }

  Future<void> _test() async {
    final url = Api.normaliseUrl(_url.text);
    if (url.isEmpty) {
      setState(() => _error = 'Enter the server address, for example 192.168.1.20:8090');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
      _found = null;
    });
    try {
      final cfg = await Api.instance.probe(url, pin: _pin);
      setState(() {
        _found = cfg;
        _url.text = url;
      });
    } on UntrustedCertificate catch (c) {
      final ok = await _askTrust(c);
      if (ok) {
        _pin = c.fingerprint;
        setState(() => _busy = false);
        return _test();
      }
      setState(() => _error = 'The certificate was not trusted.');
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    } catch (e) {
      setState(() => _error = 'Could not connect: $e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<bool> _askTrust(UntrustedCertificate c) async {
    final fp = c.fingerprint.toUpperCase();
    final short = [for (var i = 0; i < 16 && i * 2 + 2 <= fp.length; i++) fp.substring(i * 2, i * 2 + 2)].join(':');
    final r = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Trust this server?'),
        content: Text('The server uses its own HTTPS certificate.\n\n${c.subject}\n\nFingerprint (SHA-256):\n$short…\n\n'
            'Compare it with Settings ▸ Server on the web application. Trust only your company server.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(
              style: FilledButton.styleFrom(minimumSize: const Size(100, 44)),
              onPressed: () => Navigator.pop(ctx, true),
              child: const Text('Trust')),
        ],
      ),
    );
    return r == true;
  }

  Future<void> _save() async {
    await Api.instance.saveServer(_url.text, _pin);
    await Api.instance.clearSession();
    Api.instance.config = _found;
    if (!mounted) return;
    Navigator.of(context).pushAndRemoveUntil(MaterialPageRoute(builder: (_) => const LoginScreen()), (_) => false);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(18),
          children: [
            GradientHeader(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Image.asset('assets/icon/isens_logo_white.png', height: 40),
                  const SizedBox(height: 18),
                  const Text('Connect to server',
                      style: TextStyle(color: Colors.white, fontSize: 24, fontWeight: FontWeight.w700)),
                  const SizedBox(height: 6),
                  const Text('Enter the address of the Gate & Dock Tracker server on your plant network.',
                      style: TextStyle(color: Colors.white70, fontSize: 14)),
                ],
              ),
            ),
            const SizedBox(height: 22),
            const Text('Server URL', style: TextStyle(fontWeight: FontWeight.w600, color: Brand.ink)),
            const SizedBox(height: 8),
            TextField(
              key: const Key('server_url'),
              controller: _url,
              keyboardType: TextInputType.url,
              autocorrect: false,
              decoration: const InputDecoration(hintText: 'http://192.168.1.20:8090', prefixIcon: Icon(Icons.dns_outlined)),
              onSubmitted: (_) => _test(),
            ),
            const SizedBox(height: 6),
            const Text('Ask the administrator for the address (Settings ▸ Server ▸ Access addresses).',
                style: TextStyle(color: Brand.muted, fontSize: 12.5)),
            if (_error != null) ...[
              const SizedBox(height: 14),
              _Banner(_error!, error: true),
            ],
            if (_found != null) ...[
              const SizedBox(height: 14),
              _Banner('Connected to ${_found!['company_name']} · ${_found!['plant_name']} (v${_found!['version']})'),
            ],
            const SizedBox(height: 18),
            if (_found == null)
              FilledButton.icon(
                key: const Key('test_server'),
                onPressed: _busy ? null : _test,
                icon: _busy
                    ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                    : const Icon(Icons.wifi_find),
                label: Text(_busy ? 'Connecting…' : 'Test connection'),
              )
            else ...[
              FilledButton.icon(
                  key: const Key('save_server'), onPressed: _save, icon: const Icon(Icons.check), label: const Text('Save & continue')),
              const SizedBox(height: 10),
              OutlinedButton(onPressed: () => setState(() => _found = null), child: const Text('Change address')),
            ],
          ],
        ),
      ),
    );
  }
}

class _Banner extends StatelessWidget {
  final String text;
  final bool error;
  const _Banner(this.text, {this.error = false});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: error ? const Color(0xFFFDEAEA) : Brand.teal50,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(
        children: [
          Icon(error ? Icons.error_outline : Icons.check_circle, color: error ? Brand.red : Brand.teal),
          const SizedBox(width: 10),
          Expanded(child: Text(text, style: TextStyle(color: error ? const Color(0xFF9E2A2A) : const Color(0xFF13776F)))),
        ],
      ),
    );
  }
}
