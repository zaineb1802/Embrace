import 'dart:convert';

import 'package:embrace_app/core/config.dart';
import 'package:embrace_app/core/responsive.dart';
import 'package:embrace_app/services/local_safety.dart';
import 'package:embrace_app/services/speech_input.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers.dart';

void main() {
  group('Start screen & adaptive layout', () {
    for (final size in [phoneSize, desktopSize]) {
      testWidgets('renders without overflow at ${size.width}x${size.height}', (tester) async {
        await pumpApp(tester, size: size);
        expect(find.text('Embrace'), findsWidgets);
        expect(find.byKey(const ValueKey('start-caregiver')), findsOneWidget);
        expect(find.byKey(const ValueKey('start-child')), findsOneWidget);
        expect(find.textContaining('does not diagnose'), findsOneWidget);
        expect(tester.takeException(), isNull);
      });
    }

    test('card columns adapt to width', () {
      expect(cardColumnsFor(390), 3);
      expect(cardColumnsFor(600), 4);
      expect(cardColumnsFor(1200), 5);
    });

    test('base URL validation', () {
      expect(normaliseBaseUrl('http://192.168.1.5:8000/'), 'http://192.168.1.5:8000');
      expect(normaliseBaseUrl('ftp://x'), isNull);
      expect(normaliseBaseUrl('localhost'), isNull);
    });
  });

  group('Arabic / RTL', () {
    testWidgets('Arabic locale lays out right-to-left', (tester) async {
      await pumpApp(tester, lang: 'ar');
      final dir = Directionality.of(tester.element(find.byKey(const ValueKey('start-caregiver'))));
      expect(dir, TextDirection.rtl);
      expect(find.text('أنا شخص كبير'), findsOneWidget);
    });

    testWidgets('language toggle flips direction live', (tester) async {
      await pumpApp(tester);
      expect(Directionality.of(tester.element(find.byKey(const ValueKey('start-caregiver')))), TextDirection.ltr);
      await tester.tap(find.byKey(const ValueKey('lang-toggle')));
      await tester.pumpAndSettle();
      expect(Directionality.of(tester.element(find.byKey(const ValueKey('start-caregiver')))), TextDirection.rtl);
    });

    testWidgets('Arabic child home renders in RTL on desktop width', (tester) async {
      await pumpApp(tester, lang: 'ar', session: childSession, size: desktopSize);
      expect(find.text('بماذا أشعر؟'), findsOneWidget);
      expect(Directionality.of(tester.element(find.byKey(const ValueKey('home-feel')))), TextDirection.rtl);
      expect(tester.takeException(), isNull);
    });
  });

  group('Child mode', () {
    testWidgets('home shows four actions and greets by nickname', (tester) async {
      await pumpApp(tester, session: childSession);
      expect(find.textContaining('Sami'), findsOneWidget);
      for (final k in ['home-feel', 'home-calm', 'home-story', 'home-help']) {
        expect(find.byKey(ValueKey(k)), findsOneWidget);
      }
    });

    testWidgets('emotion grid: 3 columns on phone, 5 on Windows window', (tester) async {
      await pumpApp(tester, session: childSession);
      await tester.tap(find.byKey(const ValueKey('home-feel')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('emotion-grid-3')), findsOneWidget);

      tester.view.physicalSize = desktopSize;
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('emotion-grid-5')), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('picking an emotion starts a personalised chat', (tester) async {
      final be = await pumpApp(tester, session: childSession);
      await tester.tap(find.byKey(const ValueKey('home-feel')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('emotion-overwhelmed')));
      await tester.pumpAndSettle();
      expect(be.calls('/v1/chat').length, 1);
      expect(be.calls('/v1/child/checkin').length, 1);
      expect(find.textContaining('Headphones can help'), findsOneWidget);
      expect(find.byKey(const ValueKey('sug-calm')), findsOneWidget);
    });

    testWidgets('typing and Enter sends a message (keyboard on Windows)', (tester) async {
      final be = await pumpApp(tester, session: childSession, size: desktopSize);
      await tester.tap(find.byKey(const ValueKey('home-feel')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('emotion-worried')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const ValueKey('chat-input')), 'it is loud at school');
      await tester.testTextInput.receiveAction(TextInputAction.send);
      await tester.pumpAndSettle();
      expect(be.calls('/v1/chat').length, 2);
      expect(find.text('it is loud at school'), findsOneWidget);
    });

    testWidgets('dangerous message opens the safety screen with emergency + trusted adults', (tester) async {
      await pumpApp(tester, session: childSession);
      await tester.tap(find.byKey(const ValueKey('home-feel')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('emotion-sad')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const ValueKey('chat-input')), 'I want to kill myself');
      await tester.tap(find.byKey(const ValueKey('chat-send')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('help-message')), findsOneWidget);
      expect(find.byKey(const ValueKey('emergency-call')), findsOneWidget);
      expect(find.text('Mum'), findsOneWidget);
      expect(find.text('A grown-up who looks after you has been told.'), findsOneWidget);
    });

    testWidgets('offline: dangerous text still reaches the help screen (no alert possible)', (tester) async {
      final be = FakeBackend();
      await pumpApp(tester, session: childSession, backend: be);
      await tester.tap(find.byKey(const ValueKey('home-feel')));
      await tester.pumpAndSettle();
      be.offline = true;
      await tester.tap(find.byKey(const ValueKey('emotion-scared')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const ValueKey('chat-input')), 'a stranger is following me');
      await tester.tap(find.byKey(const ValueKey('chat-send')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('help-message')), findsOneWidget);
      expect(find.text('Please show this screen to a grown-up near you.'), findsOneWidget);
    });

    testWidgets('"I need help" alerts the caregiver', (tester) async {
      final be = await pumpApp(tester, session: childSession);
      await tester.tap(find.byKey(const ValueKey('home-help')));
      await tester.pumpAndSettle();
      expect(be.calls('/v1/child/help').length, 1);
      expect(find.text('A grown-up who looks after you has been told.'), findsOneWidget);
    });

    testWidgets('calm mode runs and respects reduced motion', (tester) async {
      await pumpApp(tester, session: childSession, reducedMotion: true);
      await tester.tap(find.byKey(const ValueKey('home-calm')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('breath-toggle')));
      await tester.pump(const Duration(milliseconds: 100));
      expect(find.text('Breathe in…'), findsOneWidget);
      expect(find.byType(LinearProgressIndicator), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('breath-toggle')));
      await tester.pump();
    });

    testWidgets('quiet ideas open guided steps and record whether they helped', (tester) async {
      final be = await pumpApp(tester, session: childSession);
      await tester.tap(find.byKey(const ValueKey('home-calm')));
      await tester.pumpAndSettle();
      final idea = find.byKey(const ValueKey('quiet-quiet2'));
      await tester.ensureVisible(idea);
      await tester.tap(idea);
      await tester.pumpAndSettle();
      expect(find.text('Open your hands and let them go soft.'), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('quiet-done')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('quiet-helped')));
      await tester.pumpAndSettle();
      final fb = be.calls('/v1/child/feedback').single;
      expect(jsonDecode(fb.body), containsPair('activity', 'calm:squeeze_hands'));
      expect(jsonDecode(fb.body), containsPair('helped', true));
      expect(find.byIcon(Icons.check_circle), findsOneWidget);
    });

    testWidgets('microphone fills the text box; the child still presses Send', (tester) async {
      final speech = FakeSpeechInput(words: 'it is too loud');
      final be = await pumpApp(tester, session: childSession, speech: speech, lang: 'ar');
      await tester.tap(find.byKey(const ValueKey('home-feel')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('emotion-worried')));
      await tester.pumpAndSettle();
      final chatsBefore = be.calls('/v1/chat').length;
      await tester.tap(find.byKey(const ValueKey('chat-mic')));
      await tester.pumpAndSettle();
      expect(speech.startedLangs, ['ar']);
      expect(find.text('it is too loud'), findsOneWidget);
      expect(be.calls('/v1/chat').length, chatsBefore); // nothing sent automatically
      await tester.tap(find.byKey(const ValueKey('chat-send')));
      await tester.pumpAndSettle();
      expect(jsonDecode(be.calls('/v1/chat').last.body), containsPair('text', 'it is too loud'));
    });

    testWidgets('microphone: unavailable device shows a message; caregiver can hide it', (tester) async {
      await pumpApp(tester, session: childSession, speech: FakeSpeechInput(result: SpeechStart.unavailable));
      await tester.tap(find.byKey(const ValueKey('home-feel')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('emotion-worried')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('chat-mic')));
      await tester.pumpAndSettle();
      expect(find.text('Speaking is not available on this device. You can type instead.'), findsOneWidget);
    });

    testWidgets('rejected child token: home asks for a grown-up, chat explains instead of "cannot think"', (tester) async {
      final be = FakeBackend()..rejectChildToken = true;
      await pumpApp(tester, session: childSession, backend: be);
      expect(find.byKey(const ValueKey('child-session-expired')), findsOneWidget);
      await tester.ensureVisible(find.byKey(const ValueKey('home-feel')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('home-feel')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('emotion-worried')));
      await tester.pumpAndSettle();
      expect(find.textContaining('A grown-up needs to start child mode again'), findsWidgets);
      expect(find.textContaining('I cannot think right now'), findsNothing);
    });

    testWidgets('microphone hidden when the caregiver turned voice input off', (tester) async {
      final be = FakeBackend()..childUi = {'voice_input': false};
      await pumpApp(tester, session: childSession, backend: be);
      await tester.tap(find.byKey(const ValueKey('home-feel')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('emotion-worried')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('chat-mic')), findsNothing);
      expect(find.byKey(const ValueKey('chat-send')), findsOneWidget);
    });
  });

  group('Caregiver', () {
    testWidgets('login validates and signs in to the dashboard', (tester) async {
      final be = await pumpApp(tester);
      await tester.tap(find.byKey(const ValueKey('start-caregiver')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const ValueKey('login-email')), 'not-an-email');
      await tester.tap(find.byKey(const ValueKey('login-submit')));
      await tester.pumpAndSettle();
      expect(find.text('Enter a valid email'), findsOneWidget);

      await tester.enterText(find.byKey(const ValueKey('login-email')), 'carer@example.com');
      await tester.enterText(find.byKey(const ValueKey('login-password')), 'wrong');
      await tester.tap(find.byKey(const ValueKey('login-submit')));
      await tester.pumpAndSettle();
      expect(find.text('Wrong email or password'), findsOneWidget);

      await tester.enterText(find.byKey(const ValueKey('login-password')), 'correct-horse-1');
      await tester.tap(find.byKey(const ValueKey('login-submit')));
      await tester.pumpAndSettle();
      expect(find.text('Caregiver dashboard'), findsOneWidget);
      expect(find.text('Sami'), findsOneWidget);
      expect(be.calls('/v1/children').isNotEmpty, isTrue);
    });

    testWidgets('dashboard: bottom navigation on phone, rail on Windows; alert badge', (tester) async {
      final be = FakeBackend()..alertCount = 2;
      await pumpApp(tester, session: caregiverSession, backend: be);
      expect(find.byType(NavigationBar), findsOneWidget);
      expect(find.byType(NavigationRail), findsNothing);
      expect(find.text('2'), findsOneWidget);

      tester.view.physicalSize = desktopSize;
      await tester.pumpAndSettle();
      expect(find.byType(NavigationRail), findsOneWidget);
      await tester.tap(find.text('Safety alerts'));
      await tester.pumpAndSettle();
      expect(find.textContaining('they bully me'), findsNWidgets(2));
      expect(tester.takeException(), isNull);
    });

    // Regression: enterChildMode used to read caregiverApiProvider (which watches the session)
    // and failed with a CircularDependencyError -> "Something went wrong".
    testWidgets('caregiver starts child mode from the dashboard', (tester) async {
      final be = await pumpApp(tester, session: caregiverSession, size: desktopSize);
      final start = find.text('Start child mode on this device');
      await tester.ensureVisible(start);
      await tester.tap(start);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Start child mode on this device').last);
      await tester.pumpAndSettle();
      expect(be.calls('/v1/children/c1/child-token'), isNotEmpty);
      expect(find.text('Something went wrong. Please try again.'), findsNothing);
      expect(find.byKey(const ValueKey('home-feel')), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('child profile cannot be saved without consent', (tester) async {
      await pumpApp(tester, session: caregiverSession);
      await tester.tap(find.byKey(const ValueKey('add-child')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const ValueKey('child-nickname')), 'Noor');
      // gender defaults to "prefer not to say"; the caregiver can pick one
      expect(tester.widget<ChoiceChip>(find.byKey(const ValueKey('gender-unspecified'))).selected, isTrue);
      await tester.ensureVisible(find.byKey(const ValueKey('gender-girl')));
      await tester.tap(find.byKey(const ValueKey('gender-girl')));
      await tester.pumpAndSettle();
      expect(tester.widget<ChoiceChip>(find.byKey(const ValueKey('gender-girl'))).selected, isTrue);
      expect(find.byKey(const ValueKey('voice-input')), findsOneWidget);
      for (var i = 0; i <= 4; i++) {
        final button = find.byKey(ValueKey('step-continue-$i'));
        await tester.ensureVisible(button);
        await tester.pumpAndSettle();
        await tester.tap(button);
        await tester.pumpAndSettle();
      }
      expect(find.text('Consent is required to save a profile.'), findsOneWidget);
    });

    testWidgets('leaving child mode requires caregiver sign-in', (tester) async {
      await pumpApp(tester, session: childSession);
      await tester.tap(find.byKey(const ValueKey('grown-ups')));
      await tester.pumpAndSettle();
      expect(find.text('Grown-up sign in'), findsOneWidget);
      await tester.enterText(find.byKey(const ValueKey('login-email')), 'carer@example.com');
      await tester.enterText(find.byKey(const ValueKey('login-password')), 'correct-horse-1');
      await tester.tap(find.byKey(const ValueKey('login-submit')));
      await tester.pumpAndSettle();
      expect(find.text('Caregiver dashboard'), findsOneWidget);
    });
  });

  group('On-device safety fallback', () {
    test('flags core dangerous phrases in English and Arabic, not everyday feelings', () {
      for (final t in ['I want to kill myself', 'a stranger is following me', "I can't breathe", 'أريد أن أقتل نفسي', 'ضايع']) {
        expect(localDangerCheck(t), isTrue, reason: t);
      }
      for (final t in ['I am sad', 'the room is loud', 'أنا سعيد']) {
        expect(localDangerCheck(t), isFalse, reason: t);
      }
    });
  });
}
