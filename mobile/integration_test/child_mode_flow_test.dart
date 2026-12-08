// Drives the real Windows/Android app against a running backend.
// Run: flutter test integration_test/child_mode_flow_test.dart -d windows
//   --dart-define=IT_BASE_URL=http://127.0.0.1:8012 --dart-define=IT_EMAIL=... --dart-define=IT_PASSWORD=...
import 'package:embrace_app/app.dart';
import 'package:embrace_app/services/storage.dart';
import 'package:embrace_app/state/providers.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

const _base = String.fromEnvironment('IT_BASE_URL');
const _email = String.fromEnvironment('IT_EMAIL');
const _password = String.fromEnvironment('IT_PASSWORD');

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('caregiver signs in and starts child mode', (tester) async {
    if (_base.isEmpty) return; // needs a live backend
    SharedPreferences.setMockInitialValues({'base_url': _base, 'language': 'en'});
    final prefs = PrefsStore(await SharedPreferences.getInstance());
    final errors = <Object>[];
    final oldOnError = FlutterError.onError;
    FlutterError.onError = (d) { errors.add(d.exception); oldOnError?.call(d); };

    await tester.pumpWidget(ProviderScope(
      retry: (_, _) => null,
      overrides: [
        prefsStoreProvider.overrideWithValue(prefs),
        tokenStoreProvider.overrideWithValue(MemoryTokenStore()),
      ],
      child: const EmbraceApp(),
    ));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const ValueKey('start-caregiver')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const ValueKey('login-email')), _email);
    await tester.enterText(find.byKey(const ValueKey('login-password')), _password);
    await tester.tap(find.byKey(const ValueKey('login-submit')));
    await _settle(tester);

    final start = find.text('Start child mode on this device');
    expect(start, findsWidgets, reason: 'dashboard with a child card');
    await tester.ensureVisible(start.first);
    await tester.tap(start.first);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Start child mode on this device').last); // confirm dialog button
    await _settle(tester);

    expect(find.text('Something went wrong. Please try again.'), findsNothing);
    expect(find.byKey(const ValueKey('home-feel')), findsOneWidget);
    FlutterError.onError = oldOnError;
    expect(errors, isEmpty);
  });
}

Future<void> _settle(WidgetTester tester) async {
  for (var i = 0; i < 30; i++) {
    await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 200)));
    await tester.pump(const Duration(milliseconds: 100));
  }
}
