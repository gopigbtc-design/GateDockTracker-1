import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../api.dart';
import '../theme.dart';
import '../widgets.dart';

/// Shows the scanned gate pass and the next allowed action for the signed-in role.
class ResultScreen extends StatefulWidget {
  final Map<String, dynamic> result;
  final List<Map<String, dynamic>> docks;
  final int? dockId;
  final Future<void> Function(int?) onDockChanged;

  const ResultScreen({super.key, required this.result, required this.docks, required this.dockId, required this.onDockChanged});

  @override
  State<ResultScreen> createState() => _ResultScreenState();
}

class _ResultScreenState extends State<ResultScreen> {
  late Map<String, dynamic> _r = widget.result;
  late int? _dockId = widget.dockId;
  bool _busy = false;
  bool _done = false;
  String? _error;

  Map<String, dynamic> get trip => Map<String, dynamic>.from(_r['trip'] as Map);
  String? get next => _r['next_action'] as String?;

  static const _icons = {
    'gate_in': Icons.login,
    'dock_start': Icons.play_circle_outline,
    'dock_end': Icons.stop_circle_outlined,
    'gate_out': Icons.logout,
  };

  Future<void> _act() async {
    final a = next;
    if (a == null) return;
    if (a == 'dock_start' && _dockId == null) {
      setState(() => _error = 'Select the dock first.');
      HapticFeedback.heavyImpact();
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final r = await Api.instance.action(trip['code'] as String, a, dockId: a == 'dock_start' ? _dockId : null);
      HapticFeedback.mediumImpact();
      SystemSound.play(SystemSoundType.click);
      if (a == 'dock_start') await widget.onDockChanged(_dockId);
      setState(() {
        _r = r;
        _done = true;
      });
    } on ApiException catch (e) {
      HapticFeedback.heavyImpact();
      setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = trip;
    final ok = next != null || _done;
    final dock = t['dock'] as Map?;
    return Scaffold(
      appBar: AppBar(title: Text(t['vehicle_no'] as String, style: const TextStyle(fontWeight: FontWeight.w700))),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(14),
          children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Row(children: [
                  CircleAvatar(
                    radius: 26,
                    backgroundColor: ok ? Brand.teal : Brand.red,
                    child: Icon(ok ? Icons.check : Icons.close, color: Colors.white, size: 30),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text(
                        _done ? 'Done · ${_r['message']}' : (_r['message'] as String? ?? ''),
                        key: const Key('result_message'),
                        style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700, color: Brand.ink),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        (_r['hint'] as String?)?.isNotEmpty == true ? _r['hint'] as String : 'Gate code ${t['code']} · ${t['ref_no']}',
                        style: const TextStyle(color: Brand.muted, fontSize: 13),
                      ),
                    ]),
                  ),
                ]),
              ),
            ),
            const SizedBox(height: 12),
            Card(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(16, 10, 16, 10),
                child: Column(children: [
                  Row(children: [const Spacer(), StatusChip(t['status'] as String)]),
                  InfoRow('Vehicle', t['vehicle_no'] as String, strong: true),
                  InfoRow('Driver', '${t['driver_name']}'),
                  InfoRow('Mobile', '${t['driver_mobile']}'),
                  InfoRow('Transporter', (t['transporter'] as String?)?.isNotEmpty == true ? t['transporter'] as String : '—'),
                  InfoRow('Purpose', '${t['purpose']}${(t['po_ref'] as String?)?.isNotEmpty == true ? ' · ${t['po_ref']}' : ''}'),
                  if (t['gate_in_at'] != null) InfoRow('Gate entry', '${fmtTime(t['gate_in_at'] as String?)} · waiting ${fmtMin(t['waiting_min'])}'),
                  if (t['dock_start_at'] != null)
                    InfoRow('Docking', '${dock?['code'] ?? ''} · from ${fmtTime(t['dock_start_at'] as String?)} · ${fmtMin(t['dock_min'])}'),
                  if (t['gate_out_at'] != null) InfoRow('Gate exit', '${fmtTime(t['gate_out_at'] as String?)} · total ${fmtMin(t['total_min'])}'),
                ]),
              ),
            ),
            if (next == 'dock_start' && !_done) ...[
              const SizedBox(height: 14),
              const Text('Select dock', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15, color: Brand.ink)),
              const SizedBox(height: 8),
              Wrap(spacing: 8, runSpacing: 8, children: [
                for (final d in widget.docks)
                  ChoiceChip(
                    key: Key('dock_${d['code']}'),
                    label: Text(d['occupied_by'] == null ? '${d['code']}' : '${d['code']} (busy)'),
                    selected: _dockId == d['id'],
                    onSelected: d['occupied_by'] != null ? null : (_) => setState(() => _dockId = d['id'] as int),
                    selectedColor: Brand.teal50,
                    labelStyle: TextStyle(
                        fontWeight: FontWeight.w600, color: _dockId == d['id'] ? const Color(0xFF13776F) : Brand.ink),
                  ),
              ]),
              if (widget.docks.isEmpty)
                const Text('No docks are set up. Ask the administrator.', style: TextStyle(color: Brand.red)),
            ],
            if (_error != null)
              Padding(
                padding: const EdgeInsets.only(top: 12),
                child: Text(_error!, key: const Key('action_error'), style: const TextStyle(color: Brand.red, fontWeight: FontWeight.w600)),
              ),
            const SizedBox(height: 18),
            if (next != null && !_done)
              FilledButton.icon(
                key: const Key('do_action'),
                onPressed: _busy ? null : _act,
                icon: Icon(_icons[next] ?? Icons.check),
                label: Text(_busy ? 'Saving…' : (_r['next_label'] as String? ?? 'Confirm')),
              ),
            if (_done && next != null) ...[
              FilledButton.icon(
                key: const Key('next_action'),
                onPressed: () => setState(() => _done = false),
                icon: Icon(_icons[next] ?? Icons.arrow_forward),
                label: Text('Next: ${_r['next_label']}'),
              ),
              const SizedBox(height: 10),
            ],
            const SizedBox(height: 10),
            OutlinedButton.icon(
              key: const Key('new_scan'),
              onPressed: () => Navigator.pop(context),
              icon: const Icon(Icons.qr_code_scanner),
              label: const Text('New scan'),
            ),
          ],
        ),
      ),
    );
  }
}
