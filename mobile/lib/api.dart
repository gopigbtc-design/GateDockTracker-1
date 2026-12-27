import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:crypto/crypto.dart';
import 'package:http/http.dart' as http;
import 'package:http/io_client.dart';
import 'package:shared_preferences/shared_preferences.dart';

class ApiException implements Exception {
  final String message;
  final int status;
  ApiException(this.message, [this.status = 0]);
  @override
  String toString() => message;
}

/// Thrown when an HTTPS server uses a certificate the device does not trust yet.
class UntrustedCertificate implements Exception {
  final String fingerprint;
  final String subject;
  UntrustedCertificate(this.fingerprint, this.subject);
}

/// Talks to the Gate & Dock Tracker server. Keeps server URL, session token and the
/// pinned certificate fingerprint (for the server's own local HTTPS certificate).
class Api {
  Api._();
  static final Api instance = Api._();

  String baseUrl = '';
  String token = '';
  String pinnedSha256 = '';
  Map<String, dynamic>? user;
  Map<String, dynamic>? config;
  String? _lastBadFingerprint;
  String? _lastBadSubject;
  http.Client? _client;

  static const _kUrl = 'server_url';
  static const _kToken = 'token';
  static const _kPin = 'cert_pin';
  static const _kUser = 'user';

  Future<void> load() async {
    final p = await SharedPreferences.getInstance();
    baseUrl = p.getString(_kUrl) ?? '';
    token = p.getString(_kToken) ?? '';
    pinnedSha256 = p.getString(_kPin) ?? '';
    final u = p.getString(_kUser);
    if (u != null && u.isNotEmpty) {
      try {
        user = jsonDecode(u) as Map<String, dynamic>;
      } catch (_) {
        user = null;
      }
    }
    _client = null;
  }

  Future<void> saveServer(String url, String pin) async {
    final p = await SharedPreferences.getInstance();
    baseUrl = url;
    pinnedSha256 = pin;
    await p.setString(_kUrl, url);
    await p.setString(_kPin, pin);
    _client = null;
  }

  Future<void> saveSession(String t, Map<String, dynamic> u) async {
    final p = await SharedPreferences.getInstance();
    token = t;
    user = u;
    await p.setString(_kToken, t);
    await p.setString(_kUser, jsonEncode(u));
  }

  Future<void> clearSession() async {
    final p = await SharedPreferences.getInstance();
    token = '';
    user = null;
    await p.remove(_kToken);
    await p.remove(_kUser);
  }

  /// Normalises what the user typed: adds http:// and removes trailing slashes / paths.
  static String normaliseUrl(String input) {
    var s = input.trim();
    if (s.isEmpty) return s;
    if (!s.startsWith('http://') && !s.startsWith('https://')) s = 'http://$s';
    final uri = Uri.tryParse(s);
    if (uri == null || uri.host.isEmpty) return '';
    return '${uri.scheme}://${uri.host}${uri.hasPort ? ':${uri.port}' : ''}';
  }

  http.Client _buildClient(String pin) {
    final hc = HttpClient()
      ..connectionTimeout = const Duration(seconds: 8)
      ..badCertificateCallback = (X509Certificate cert, String host, int port) {
        final fp = sha256.convert(cert.der).toString();
        if (pin.isNotEmpty && fp == pin) return true;
        _lastBadFingerprint = fp;
        _lastBadSubject = cert.subject;
        return false;
      };
    return IOClient(hc);
  }

  http.Client get client => _client ??= _buildClient(pinnedSha256);

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        if (token.isNotEmpty) 'Authorization': 'Bearer $token',
      };

  String _errorMessage(http.Response r) {
    try {
      final d = jsonDecode(utf8.decode(r.bodyBytes));
      final det = d is Map ? d['detail'] : null;
      if (det is String) return det;
      if (det is Map && det['message'] is String) return det['message'] as String;
    } catch (_) {}
    if (r.statusCode == 401) return 'Session expired. Please sign in again.';
    if (r.statusCode == 402) return 'The server license is not active. Contact the administrator.';
    return 'Server error (${r.statusCode}).';
  }

  Future<dynamic> _send(String method, String path, {Object? body, String? base, http.Client? useClient}) async {
    final url = Uri.parse('${base ?? baseUrl}$path');
    final c = useClient ?? client;
    http.Response r;
    try {
      final req = http.Request(method, url)..headers.addAll(_headers);
      if (body != null) req.body = jsonEncode(body);
      final streamed = await c.send(req).timeout(const Duration(seconds: 15));
      r = await http.Response.fromStream(streamed);
    } on HandshakeException {
      if (_lastBadFingerprint != null) {
        throw UntrustedCertificate(_lastBadFingerprint!, _lastBadSubject ?? '');
      }
      throw ApiException('Secure connection failed. Check the server address.');
    } on TimeoutException {
      throw ApiException('The server did not respond. Check Wi-Fi and the server address.');
    } on SocketException {
      throw ApiException('Cannot reach the server. Check Wi-Fi and the server address.');
    } on http.ClientException catch (e) {
      throw ApiException('Connection error: ${e.message}');
    }
    if (r.statusCode >= 200 && r.statusCode < 300) {
      if (r.bodyBytes.isEmpty) return null;
      final ct = r.headers['content-type'] ?? '';
      if (ct.contains('application/json')) return jsonDecode(utf8.decode(r.bodyBytes));
      return r.bodyBytes;
    }
    throw ApiException(_errorMessage(r), r.statusCode);
  }

  /// Tests a server address. Returns the public config. May throw [UntrustedCertificate].
  Future<Map<String, dynamic>> probe(String url, {String pin = ''}) async {
    _lastBadFingerprint = null;
    final c = _buildClient(pin);
    try {
      final h = await _send('GET', '/api/health', base: url, useClient: c);
      if (h is! Map || h['ok'] != true) throw ApiException('This address is not a Gate & Dock Tracker server.');
      final cfg = await _send('GET', '/api/public/config', base: url, useClient: c);
      return Map<String, dynamic>.from(cfg as Map);
    } finally {
      c.close();
    }
  }

  Future<Map<String, dynamic>> loadConfig() async {
    final cfg = await _send('GET', '/api/public/config');
    config = Map<String, dynamic>.from(cfg as Map);
    return config!;
  }

  Future<Uint8List?> image(String path) async {
    try {
      final r = await _send('GET', path);
      return r is Uint8List ? r : null;
    } catch (_) {
      return null;
    }
  }

  Future<Map<String, dynamic>> login(String username, String password) async {
    final r = await _send('POST', '/api/auth/login', body: {'username': username, 'password': password, 'client': 'mobile'});
    final m = Map<String, dynamic>.from(r as Map);
    await saveSession(m['token'] as String, Map<String, dynamic>.from(m['user'] as Map));
    return m;
  }

  Future<Map<String, dynamic>> me() async => Map<String, dynamic>.from(await _send('GET', '/api/auth/me') as Map);

  Future<void> changePassword(String current, String next) async {
    final r = await _send('POST', '/api/auth/change-password', body: {'current_password': current, 'new_password': next});
    final m = Map<String, dynamic>.from(r as Map);
    await saveSession(m['token'] as String, Map<String, dynamic>.from(m['user'] as Map));
  }

  Future<Map<String, dynamic>> lookup(String code) async =>
      Map<String, dynamic>.from(await _send('POST', '/api/scan/lookup', body: {'code': code}) as Map);

  Future<Map<String, dynamic>> action(String code, String action, {int? dockId}) async =>
      Map<String, dynamic>.from(await _send('POST', '/api/scan/action',
          body: {'code': code, 'action': action, 'dock_id': dockId, 'source': 'mobile'}) as Map);

  Future<Map<String, dynamic>> today() async => Map<String, dynamic>.from(await _send('GET', '/api/scan/today') as Map);

  Future<List<Map<String, dynamic>>> docks() async {
    final r = await _send('GET', '/api/scan/docks') as List;
    return r.map((e) => Map<String, dynamic>.from(e as Map)).toList();
  }
}
