import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gatedock/api.dart';
import 'package:gatedock/scanner.dart';
import 'package:gatedock/widgets.dart';

void main() {
  test('extracts the 4-digit gate code from scanned text', () {
    expect(ScannerService.extractCode('4827'), '4827');
    expect(ScannerService.extractCode(' 4827\n'), '4827');
    expect(ScannerService.extractCode('GP-4827'), '4827');
    expect(ScannerService.extractCode('12'), isNull);
  });

  test('normalises the server URL', () {
    expect(Api.normaliseUrl('192.168.1.20:8090'), 'http://192.168.1.20:8090');
    expect(Api.normaliseUrl('https://gate.local:8443/login'), 'https://gate.local:8443');
    expect(Api.normaliseUrl(''), '');
  });

  testWidgets('keypad reports keys', (tester) async {
    final keys = <String>[];
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: Keypad(onKey: keys.add))));
    await tester.tap(find.byKey(const Key('key_4')));
    await tester.tap(find.byKey(const Key('key_<')));
    expect(keys, ['4', '<']);
  });
}
