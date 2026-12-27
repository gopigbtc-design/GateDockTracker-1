import 'package:flutter/material.dart';

import 'theme.dart';

class GradientHeader extends StatelessWidget {
  final Widget child;
  final EdgeInsets padding;
  const GradientHeader({super.key, required this.child, this.padding = const EdgeInsets.fromLTRB(18, 16, 18, 18)});

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: padding,
      decoration: BoxDecoration(gradient: Brand.gradient, borderRadius: BorderRadius.circular(20)),
      child: child,
    );
  }
}

class StatusChip extends StatelessWidget {
  final String status;
  const StatusChip(this.status, {super.key});

  @override
  Widget build(BuildContext context) {
    final c = statusColor(status);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(color: c.withAlpha(30), borderRadius: BorderRadius.circular(99)),
      child: Text(statusLabels[status] ?? status, style: TextStyle(color: c, fontWeight: FontWeight.w600, fontSize: 12)),
    );
  }
}

class InfoRow extends StatelessWidget {
  final String label;
  final String value;
  final bool strong;
  const InfoRow(this.label, this.value, {super.key, this.strong = false});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(width: 108, child: Text(label, style: const TextStyle(color: Brand.muted, fontSize: 14))),
          Expanded(
            child: Text(value,
                style: TextStyle(
                    fontSize: strong ? 18 : 15, fontWeight: strong ? FontWeight.w700 : FontWeight.w500, color: Brand.ink)),
          ),
        ],
      ),
    );
  }
}

/// Large numeric keypad for typing the 4-digit gate code when the QR cannot be scanned.
class Keypad extends StatelessWidget {
  final void Function(String key) onKey;
  const Keypad({super.key, required this.onKey});

  @override
  Widget build(BuildContext context) {
    const keys = ['1', '2', '3', '4', '5', '6', '7', '8', '9', 'C', '0', '<'];
    return GridView.count(
      crossAxisCount: 3,
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      mainAxisSpacing: 8,
      crossAxisSpacing: 8,
      childAspectRatio: 2.1,
      children: keys.map((k) {
        Widget label;
        if (k == '<') {
          label = const Icon(Icons.backspace_outlined, color: Colors.white);
        } else if (k == 'C') {
          label = const Icon(Icons.refresh, color: Colors.white);
        } else {
          label = Text(k, style: const TextStyle(color: Colors.white, fontSize: 24, fontWeight: FontWeight.w600));
        }
        return Material(
          color: const Color(0x29FFFFFF),
          borderRadius: BorderRadius.circular(12),
          child: InkWell(
            key: Key('key_$k'),
            borderRadius: BorderRadius.circular(12),
            onTap: () => onKey(k),
            child: Center(child: label),
          ),
        );
      }).toList(),
    );
  }
}

void showMessage(BuildContext context, String msg, {bool error = false}) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(
      content: Text(msg),
      backgroundColor: error ? const Color(0xFF7D1F1F) : Brand.ink,
      behavior: SnackBarBehavior.floating,
    ));
}
