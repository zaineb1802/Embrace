import 'dart:async';
import 'dart:convert';
import 'dart:io' show SocketException;

import 'package:http/http.dart' as http;

import '../core/config.dart';
import '../models/models.dart';

class ApiException implements Exception {
  ApiException(this.statusCode, this.message);
  final int statusCode; // 0 = network/timeout
  final String message;

  bool get isNetwork => statusCode == 0;
  bool get isUnauthorized => statusCode == 401;

  @override
  String toString() => 'ApiException($statusCode): $message';
}

/// Typed client for the Embrace FastAPI backend. One implementation for Android and Windows.
class EmbraceApi {
  EmbraceApi({required this.baseUrl, http.Client? client, this.token}) : _client = client ?? http.Client();

  final String baseUrl;
  final String? token;
  final http.Client _client;

  EmbraceApi withToken(String? t) => EmbraceApi(baseUrl: baseUrl, client: _client, token: t);

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        if (token != null && token!.isNotEmpty) 'Authorization': 'Bearer $token',
      };

  Future<dynamic> _send(String method, String path, {Object? body}) async {
    final uri = Uri.parse('$baseUrl$path');
    http.Response r;
    try {
      final req = http.Request(method, uri)..headers.addAll(_headers);
      if (body != null) req.body = jsonEncode(body);
      r = await http.Response.fromStream(await _client.send(req).timeout(kRequestTimeout));
    } on TimeoutException {
      throw ApiException(0, 'timeout');
    } on SocketException catch (e) {
      throw ApiException(0, e.message);
    } on http.ClientException catch (e) {
      throw ApiException(0, e.message);
    }
    final text = utf8.decode(r.bodyBytes);
    if (r.statusCode >= 200 && r.statusCode < 300) {
      return text.isEmpty ? null : jsonDecode(text);
    }
    var msg = 'HTTP ${r.statusCode}';
    try {
      final d = jsonDecode(text);
      if (d is Map && d['detail'] is String) msg = d['detail'] as String;
    } catch (_) {}
    throw ApiException(r.statusCode, msg);
  }

  Map<String, dynamic> _map(dynamic v) => Map<String, dynamic>.from(v as Map);
  List<Map<String, dynamic>> _list(dynamic v) => (v as List).map((e) => Map<String, dynamic>.from(e as Map)).toList();

  // ---- system ----
  Future<bool> ping() async {
    try {
      await _send('GET', '/health/live');
      return true;
    } on ApiException {
      return false;
    }
  }

  // ---- auth ----
  Future<String> login(String email, String password) async =>
      _map(await _send('POST', '/v1/auth/login', body: {'email': email, 'password': password}))['access_token'] as String;

  Future<String> register(String email, String password, String name) async => _map(await _send('POST', '/v1/auth/register',
      body: {'email': email, 'password': password, 'display_name': name}))['access_token'] as String;

  // ---- caregiver ----
  Future<List<ChildProfile>> children() async => _list(await _send('GET', '/v1/children')).map(ChildProfile.fromJson).toList();

  Future<ChildProfile> saveChild(ChildProfile c) async {
    final data = c.id.isEmpty ? await _send('POST', '/v1/children', body: c.toJson()) : await _send('PUT', '/v1/children/${c.id}', body: c.toJson());
    return ChildProfile.fromJson(_map(data));
  }

  Future<void> deleteChild(String id) async => _send('DELETE', '/v1/children/$id');

  Future<ChildProfile> setMemoryConsent(String id, bool on) async =>
      ChildProfile.fromJson(_map(await _send('PUT', '/v1/children/$id/consent', body: {'consent_memory': on})));

  Future<String> childToken(String childId) async => _map(await _send('POST', '/v1/children/$childId/child-token'))['child_token'] as String;

  Future<List<MemoryItem>> memory(String childId) async =>
      _list(await _send('GET', '/v1/children/$childId/memory')).map(MemoryItem.fromJson).toList();

  Future<void> addMemory(String childId, String kind, String text) async =>
      _send('POST', '/v1/children/$childId/memory', body: {'kind': kind, 'text': text});

  Future<void> deleteMemory(String childId, String itemId) async => _send('DELETE', '/v1/children/$childId/memory/$itemId');

  Future<void> deleteChildData(String childId) async => _send('DELETE', '/v1/children/$childId/data?include_alerts=true');

  Future<List<String>> recentFeelings(String childId) async =>
      (await _send('GET', '/v1/children/$childId/checkins?limit=10') as List).map((e) => '${(e as Map)['emotion']}').toList();

  Future<List<SafetyAlert>> alerts() async => _list(await _send('GET', '/v1/alerts')).map(SafetyAlert.fromJson).toList();

  Future<void> ackAlert(String id) async => _send('POST', '/v1/alerts/$id/ack');

  Future<NotificationPrefs> notificationPrefs() async => NotificationPrefs.fromJson(_map(await _send('GET', '/v1/notifications/settings')));

  Future<NotificationPrefs> saveNotificationPrefs(NotificationPrefs p) async =>
      NotificationPrefs.fromJson(_map(await _send('PUT', '/v1/notifications/settings', body: p.toJson())));

  Future<ProviderStatus> providerStatus() async {
    final m = _map(await _send('GET', '/v1/notifications/providers'));
    return ProviderStatus(email: m['email'] == true, sms: m['sms'] == true, note: m['push_note'] as String? ?? '');
  }

  Future<List<Map<String, dynamic>>> sendTestNotification() async =>
      _list(_map(await _send('POST', '/v1/notifications/test'))['deliveries']);

  // ---- child session ----
  Future<ChildProfile> childMe() async => ChildProfile.fromJson(_map(await _send('GET', '/v1/child/me')));

  Future<ChatReply> chat({required String sessionId, required String text, String? emotion, String? lang, List<ChatMessage> recent = const []}) async {
    final turns = recent
        .where((m) => m.text.trim().isNotEmpty)
        .toList()
        .reversed
        .take(8)
        .toList()
        .reversed
        .map((m) => {'role': m.fromChild ? 'child' : 'buddy', 'text': m.text.length > 600 ? m.text.substring(0, 600) : m.text})
        .toList();
    return ChatReply.fromJson(_map(await _send('POST', '/v1/chat', body: {
      'session_id': sessionId,
      'text': text,
      'emotion': emotion,
      'lang': lang,
      'recent': turns,
    })));
  }

  Future<Story> story({required String scenario, String? emotion, String? strategy, String? lang}) async =>
      Story.fromJson(_map(await _send('POST', '/v1/story', body: {'scenario': scenario, 'emotion': emotion, 'strategy': strategy, 'lang': lang})));

  Future<void> checkin(String emotion) async => _send('POST', '/v1/child/checkin', body: {'emotion': emotion});

  Future<void> feedback(String activity, bool helped, {String? emotion}) async =>
      _send('POST', '/v1/child/feedback', body: {'activity': activity, 'helped': helped, 'emotion': emotion});

  Future<ChatReply> help({String? lang}) async => ChatReply.fromJson(_map(await _send('POST', '/v1/child/help', body: {'lang': lang})));
}
