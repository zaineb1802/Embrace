import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Secrets (tokens). Android: EncryptedSharedPreferences/Keystore. Windows: Credential Manager / DPAPI.
abstract class TokenStore {
  Future<String?> read(String key);
  Future<void> write(String key, String? value);
}

class SecureTokenStore implements TokenStore {
  const SecureTokenStore();
  static const _s = FlutterSecureStorage();

  @override
  Future<String?> read(String key) async {
    try {
      return await _s.read(key: key);
    } catch (_) {
      return null; // corrupted keystore etc.: treat as signed out
    }
  }

  @override
  Future<void> write(String key, String? value) async {
    if (value == null) {
      await _s.delete(key: key);
    } else {
      await _s.write(key: key, value: value);
    }
  }
}

/// In-memory store used by tests.
class MemoryTokenStore implements TokenStore {
  final Map<String, String> data = {};
  @override
  Future<String?> read(String key) async => data[key];
  @override
  Future<void> write(String key, String? value) async => value == null ? data.remove(key) : data[key] = value;
}

/// Non-secret preferences (language, server URL, accessibility).
class PrefsStore {
  PrefsStore(this._p);
  final SharedPreferences _p;

  String? get language => _p.getString('language');
  String? get baseUrl => _p.getString('base_url');
  bool get lowStimulation => _p.getBool('low_stimulation') ?? false;
  bool get reducedMotion => _p.getBool('reduced_motion') ?? false;
  bool get largeText => _p.getBool('large_text') ?? false;

  Future<void> setLanguage(String v) => _p.setString('language', v);
  Future<void> setBaseUrl(String v) => _p.setString('base_url', v);
  Future<void> setLowStimulation(bool v) => _p.setBool('low_stimulation', v);
  Future<void> setReducedMotion(bool v) => _p.setBool('reduced_motion', v);
  Future<void> setLargeText(bool v) => _p.setBool('large_text', v);
}
