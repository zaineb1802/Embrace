import 'package:flutter/foundation.dart';

/// Build-time API base URL: `flutter run --dart-define=API_BASE_URL=http://192.168.1.20:8000`.
const String kApiBaseUrlDefine = String.fromEnvironment('API_BASE_URL');

/// Default backend URL when nothing is configured:
/// - Android emulator reaches the host machine via 10.0.2.2
/// - Windows (and tests) use the local machine.
/// A physical phone needs the laptop's LAN IP, set in Settings or via --dart-define.
String defaultApiBaseUrl() {
  if (kApiBaseUrlDefine.isNotEmpty) return kApiBaseUrlDefine;
  if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
    return 'http://10.0.2.2:8000';
  }
  return 'http://127.0.0.1:8000';
}

/// Validates a user-entered base URL. Returns a normalised URL or null.
String? normaliseBaseUrl(String input) {
  final trimmed = input.trim().replaceAll(RegExp(r'/+$'), '');
  final uri = Uri.tryParse(trimmed);
  if (uri == null || !(uri.scheme == 'http' || uri.scheme == 'https') || uri.host.isEmpty) {
    return null;
  }
  return trimmed;
}

const Duration kRequestTimeout = Duration(seconds: 35);
const Duration kAlertPollInterval = Duration(seconds: 30);
