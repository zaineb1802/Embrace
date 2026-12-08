import 'dart:convert';

import 'package:embrace_app/app.dart';
import 'package:embrace_app/services/speech_input.dart';
import 'package:embrace_app/services/storage.dart';
import 'package:embrace_app/state/providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

const phoneSize = Size(390, 844); // Android portrait reference
const desktopSize = Size(1280, 800); // Windows laptop window

/// In-memory stand-in for the FastAPI backend. Records requests.
class FakeBackend {
  final List<http.Request> requests = [];
  bool offline = false;
  int alertCount = 0;
  Map<String, dynamic> childUi = {};
  bool rejectChildToken = false; // simulates a server restart with a new JWT secret

  static final _child = {
    'id': 'c1', 'nickname': 'Sami', 'age_band': '7-9', 'language': 'en', 'communication_style': 'short_literal',
    'sensory_preferences': ['sound_sensitive'], 'known_triggers': ['loud noises'], 'calming_activities': ['headphones', 'breathing'],
    'trusted_contacts': [{'name': 'Mum', 'relation': 'parent', 'phone': '+15550001111', 'notify': true}],
    'ui_preferences': {}, 'emergency_number': '999', 'consent_profile': true, 'consent_memory': true,
    'consent_updated_at': null, 'created_at': '2026-12-08T10:00:00Z', 'updated_at': '2026-12-08T10:00:00Z',
  };

  static Map<String, dynamic> safetyReply({String level = 'urgent', List<String> cats = const ['self_harm']}) => {
        'mode': 'safety',
        'message': 'Thank you for telling me. Please go to a trusted adult right now.',
        'suggestions': ['help', 'calm'],
        'safety': {'level': level, 'categories': cats},
        'guidance': {
          'steps': ['Go to a trusted adult now.'],
          'trusted_adults': [{'name': 'Mum', 'relation': 'parent', 'phone': '+15550001111'}],
          'emergency': level == 'urgent',
          'emergency_text': level == 'urgent' ? 'If you are in danger right now, call 999.' : null,
          'emergency_number': level == 'urgent' ? '999' : null,
        },
        'alert_id': 'a${DateTime.now().microsecondsSinceEpoch}',
        'sources': ['safety-protocol'],
        'memory_used': 0,
      };

  late final http.Client client = MockClient((req) async {
    requests.add(req);
    if (offline) throw http.ClientException('offline');
    final path = req.url.path;
    final body = req.body.isEmpty ? <String, dynamic>{} : jsonDecode(req.body) as Map<String, dynamic>;
    http.Response json(Object o, [int code = 200]) =>
        http.Response.bytes(utf8.encode(jsonEncode(o)), code, headers: {'content-type': 'application/json'});

    if (rejectChildToken && (path.startsWith('/v1/child') || path == '/v1/chat' || path == '/v1/story')) {
      return json({'detail': 'Not authenticated'}, 401);
    }
    switch ((req.method, path)) {
      case ('GET', '/health/live'):
        return json({'status': 'ok'});
      case ('POST', '/v1/auth/login'):
        return body['password'] == 'correct-horse-1' ? json({'access_token': 'cg-token', 'role': 'caregiver'}) : json({'detail': 'Wrong email or password'}, 401);
      case ('POST', '/v1/children/c1/child-token'):
        return req.headers['authorization'] == 'Bearer cg-token'
            ? json({'child_token': 'child-token', 'child_id': 'c1', 'expires_in_days': 30})
            : json({'detail': 'Not authenticated'}, 401);
      case ('GET', '/v1/children'):
        return json([_child]);
      case ('GET', '/v1/child/me'):
        return json({..._child, 'ui_preferences': childUi});
      case ('GET', '/v1/alerts'):
        return json([
          for (var i = 0; i < alertCount; i++)
            {
              'id': 'al$i', 'child_id': 'c1', 'level': 'urgent', 'categories': ['bullying'], 'excerpt_redacted': 'they bully me',
              'source': 'chat', 'status': 'open', 'deliveries': [{'channel': 'in_app', 'status': 'sent'}],
              'created_at': '2026-12-08T10:00:00Z', 'acknowledged_at': null, 'child_nickname': 'Sami',
            },
        ]);
      case ('GET', '/v1/children/c1/checkins'):
        return json([{'emotion': 'happy', 'at': '2026-12-08T10:00:00Z'}]);
      case ('POST', '/v1/chat'):
        final text = (body['text'] as String? ?? '').toLowerCase();
        if (text.contains('kill myself') || text.contains('أقتل نفسي')) return json(safetyReply());
        return json({
          'mode': 'ai', 'message': 'I hear you. Headphones can help. Do you want to try?', 'suggestions': ['calm', 'story', 'talk'],
          'safety': {'level': 'none', 'categories': []}, 'guidance': null, 'alert_id': null, 'sources': ['kb-headphones'], 'memory_used': 1,
        });
      case ('POST', '/v1/child/help'):
        return json(safetyReply(level: 'concern', cats: ['immediate_danger']));
      case ('POST', '/v1/child/checkin'):
      case ('POST', '/v1/child/feedback'):
        return json({'stored': true}, 201);
    }
    return json({'detail': 'not found'}, 404);
  });

  Iterable<http.Request> calls(String path) => requests.where((r) => r.url.path == path);
}

Future<FakeBackend> pumpApp(
  WidgetTester tester, {
  Size size = phoneSize,
  String lang = 'en',
  SessionState session = const SessionState(),
  bool reducedMotion = false,
  FakeBackend? backend,
  SpeechInput? speech,
}) async {
  final be = backend ?? FakeBackend();
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  SharedPreferences.setMockInitialValues({'language': lang, 'base_url': 'http://test.local', 'reduced_motion': reducedMotion});
  final prefs = PrefsStore(await SharedPreferences.getInstance());
  await tester.pumpWidget(ProviderScope(
    retry: (_, _) => null,
    overrides: [
      prefsStoreProvider.overrideWithValue(prefs),
      tokenStoreProvider.overrideWithValue(MemoryTokenStore()),
      httpClientProvider.overrideWithValue(be.client),
      speechInputProvider.overrideWithValue(speech ?? FakeSpeechInput()),
      initialSessionProvider.overrideWithValue(session),
    ],
    child: const EmbraceApp(),
  ));
  await tester.pumpAndSettle();
  return be;
}

const childSession = SessionState(childToken: 'child-token', childId: 'c1');
const caregiverSession = SessionState(caregiverToken: 'cg-token');

/// Speech recognizer stand-in: "hears" [words] when started.
class FakeSpeechInput implements SpeechInput {
  FakeSpeechInput({this.words = 'it is too loud', this.result = SpeechStart.listening});
  final String words;
  final SpeechStart result;
  final List<String> startedLangs = [];
  bool stopped = false;

  @override
  Future<SpeechStart> start({required String lang, required void Function(String text, bool isFinal) onResult,
      required void Function() onDone}) async {
    startedLangs.add(lang);
    if (result != SpeechStart.listening) return result;
    onResult(words, true);
    return result;
  }

  @override
  Future<void> stop() async => stopped = true;
}
