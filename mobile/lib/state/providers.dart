import 'dart:math';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;

import '../core/config.dart';
import '../models/models.dart';
import '../services/api_client.dart';
import '../services/local_safety.dart';
import '../services/speech_input.dart';
import '../services/storage.dart';

// ---------------------------------------------------------------- infrastructure
/// Overridden in main() with the loaded SharedPreferences.
final prefsStoreProvider = Provider<PrefsStore>((ref) => throw UnimplementedError('prefsStoreProvider not overridden'));
final tokenStoreProvider = Provider<TokenStore>((ref) => const SecureTokenStore());
final httpClientProvider = Provider<http.Client>((ref) => http.Client());

/// Device speech recognition for the chat box (overridden with a fake in tests).
final speechInputProvider = Provider<SpeechInput>((ref) => DeviceSpeechInput());

// ---------------------------------------------------------------- settings
class AppSettings {
  const AppSettings({required this.language, required this.baseUrl, this.lowStimulation = false, this.reducedMotion = false, this.largeText = false});
  final String language;
  final String baseUrl;
  final bool lowStimulation;
  final bool reducedMotion;
  final bool largeText;

  AppSettings copyWith({String? language, String? baseUrl, bool? lowStimulation, bool? reducedMotion, bool? largeText}) => AppSettings(
        language: language ?? this.language,
        baseUrl: baseUrl ?? this.baseUrl,
        lowStimulation: lowStimulation ?? this.lowStimulation,
        reducedMotion: reducedMotion ?? this.reducedMotion,
        largeText: largeText ?? this.largeText,
      );
}

class SettingsNotifier extends Notifier<AppSettings> {
  PrefsStore get _p => ref.read(prefsStoreProvider);

  @override
  AppSettings build() {
    final p = ref.watch(prefsStoreProvider);
    return AppSettings(
      language: p.language ?? 'en',
      baseUrl: p.baseUrl ?? defaultApiBaseUrl(),
      lowStimulation: p.lowStimulation,
      reducedMotion: p.reducedMotion,
      largeText: p.largeText,
    );
  }

  Future<void> setLanguage(String lang) async {
    state = state.copyWith(language: lang == 'ar' ? 'ar' : 'en');
    await _p.setLanguage(state.language);
  }

  Future<void> setBaseUrl(String url) async {
    state = state.copyWith(baseUrl: url);
    await _p.setBaseUrl(url);
  }

  Future<void> setLowStimulation(bool v) async {
    state = state.copyWith(lowStimulation: v);
    await _p.setLowStimulation(v);
  }

  Future<void> setReducedMotion(bool v) async {
    state = state.copyWith(reducedMotion: v);
    await _p.setReducedMotion(v);
  }

  Future<void> setLargeText(bool v) async {
    state = state.copyWith(largeText: v);
    await _p.setLargeText(v);
  }
}

final settingsProvider = NotifierProvider<SettingsNotifier, AppSettings>(SettingsNotifier.new);

// ---------------------------------------------------------------- session
class SessionState {
  const SessionState({this.caregiverToken, this.childToken, this.childId});
  final String? caregiverToken;
  final String? childToken;
  final String? childId;

  bool get isCaregiver => caregiverToken != null;
  bool get isChildMode => childToken != null;
}

/// Overridden in main() with tokens read from secure storage before the first frame.
final initialSessionProvider = Provider<SessionState>((ref) => const SessionState());

class SessionNotifier extends Notifier<SessionState> {
  TokenStore get _store => ref.read(tokenStoreProvider);

  @override
  SessionState build() => ref.read(initialSessionProvider);

  Future<void> _persist() async {
    await _store.write('caregiver_token', state.caregiverToken);
    await _store.write('child_token', state.childToken);
    await _store.write('child_id', state.childId);
  }

  Future<void> loginCaregiver(String email, String password) async {
    final token = await ref.read(apiProvider).login(email.trim(), password);
    state = SessionState(caregiverToken: token, childToken: state.childToken, childId: state.childId);
    await _persist();
  }

  Future<void> registerCaregiver(String email, String password, String name) async {
    final token = await ref.read(apiProvider).register(email.trim(), password, name.trim());
    state = SessionState(caregiverToken: token, childToken: state.childToken, childId: state.childId);
    await _persist();
  }

  /// Caregiver hands the device to the child. The caregiver token is dropped, so leaving
  /// child mode requires signing in again.
  Future<void> enterChildMode(String childId) async {
    // Use apiProvider + our own state: caregiverApiProvider watches this notifier, and reading it
    // from here is a circular dependency (Riverpod throws CircularDependencyError).
    final token = await ref.read(apiProvider).withToken(state.caregiverToken).childToken(childId);
    state = SessionState(childToken: token, childId: childId);
    await _persist();
  }

  Future<void> signOutCaregiver() async {
    state = SessionState(childToken: state.childToken, childId: state.childId);
    await _persist();
  }

  /// Called after a successful caregiver sign-in from child mode.
  Future<void> leaveChildMode() async {
    state = SessionState(caregiverToken: state.caregiverToken);
    await _persist();
  }
}

final sessionProvider = NotifierProvider<SessionNotifier, SessionState>(SessionNotifier.new);

// ---------------------------------------------------------------- API clients
final apiProvider = Provider<EmbraceApi>((ref) {
  // Only the server address matters here: changing language or accessibility settings must not
  // rebuild every API client and refetch every screen.
  final baseUrl = ref.watch(settingsProvider.select((s) => s.baseUrl));
  return EmbraceApi(baseUrl: baseUrl, client: ref.watch(httpClientProvider));
});

final caregiverApiProvider = Provider<EmbraceApi>((ref) => ref.watch(apiProvider).withToken(ref.watch(sessionProvider).caregiverToken));
final childApiProvider = Provider<EmbraceApi>((ref) => ref.watch(apiProvider).withToken(ref.watch(sessionProvider).childToken));

// ---------------------------------------------------------------- caregiver data
final childrenProvider = FutureProvider<List<ChildProfile>>((ref) => ref.watch(caregiverApiProvider).children());
final alertsProvider = FutureProvider<List<SafetyAlert>>((ref) => ref.watch(caregiverApiProvider).alerts());
final memoryProvider = FutureProvider.family<List<MemoryItem>, String>((ref, childId) => ref.watch(caregiverApiProvider).memory(childId));
final feelingsProvider = FutureProvider.family<List<String>, String>((ref, childId) => ref.watch(caregiverApiProvider).recentFeelings(childId));

// ---------------------------------------------------------------- child data
final childSelfProvider = FutureProvider<ChildProfile>((ref) => ref.watch(childApiProvider).childMe());

class ChatState {
  const ChatState({this.messages = const [], this.sending = false, this.emotion, required this.sessionId, this.lastSafety});
  final List<ChatMessage> messages;
  final bool sending;
  final String? emotion;
  final String sessionId;
  final ChatReply? lastSafety;

  ChatState copyWith({List<ChatMessage>? messages, bool? sending, String? emotion, ChatReply? lastSafety}) => ChatState(
        messages: messages ?? this.messages,
        sending: sending ?? this.sending,
        emotion: emotion ?? this.emotion,
        sessionId: sessionId,
        lastSafety: lastSafety ?? this.lastSafety,
      );
}

String _newSessionId() {
  final r = Random.secure();
  return List.generate(16, (_) => r.nextInt(36).toRadixString(36)).join();
}

class ChatNotifier extends Notifier<ChatState> {
  @override
  ChatState build() => ChatState(sessionId: _newSessionId());

  void startWithEmotion(String emotion) {
    state = ChatState(sessionId: _newSessionId(), emotion: emotion);
  }

  /// Sends a message. Returns the reply (also when it is a safety reply) or a local offline reply.
  Future<ChatReply> send(String text, {required String lang, required String offlineText, String? expiredText}) async {
    final trimmed = text.trim();
    final history = state.messages;
    state = state.copyWith(
      sending: true,
      messages: trimmed.isEmpty ? history : [...history, ChatMessage(fromChild: true, text: trimmed)],
    );
    ChatReply reply;
    try {
      reply = await ref.read(childApiProvider).chat(sessionId: state.sessionId, text: trimmed, emotion: state.emotion, lang: lang, recent: history);
    } on ApiException catch (e) {
      // Server unreachable, or child mode no longer accepted (401): keep the child safe with the
      // on-device check (no alert can be sent) and say what is going on.
      final msg = e.isUnauthorized && expiredText != null ? expiredText : offlineText;
      reply = localDangerCheck(trimmed)
          ? ChatReply(mode: 'safety', message: offlineText, suggestions: const ['help'], safetyLevel: 'urgent', categories: const ['immediate_danger'])
          : ChatReply(mode: 'offline', message: msg, suggestions: const ['calm', 'help'], safetyLevel: 'none');
    }
    state = state.copyWith(
      sending: false,
      messages: [...state.messages, ChatMessage(fromChild: false, text: reply.message, reply: reply)],
      lastSafety: reply.isSafety ? reply : null,
    );
    return reply;
  }
}

final chatProvider = NotifierProvider<ChatNotifier, ChatState>(ChatNotifier.new);
