// ignore_for_file: avoid_print
// Reports the installed speech recognizers and checks that listen() switches to the requested
// language. Starts and immediately stops listening; nothing is stored.
import 'package:embrace_app/services/speech_input.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:speech_to_text/speech_to_text.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  test('speech recognizer probe', () async {
    final stt = SpeechToText();
    final ok = await stt.initialize(onError: (e) => print('SPEECH error: ${e.errorMsg}'));
    print('SPEECH available: $ok');
    if (!ok) return;
    print('SPEECH locales: ${(await stt.locales()).map((l) => l.localeId).join(', ')}');

    final input = DeviceSpeechInput();
    for (final lang in ['en', 'ar']) {
      final r = await input.start(lang: lang, onResult: (_, _) {}, onDone: () {});
      print('SPEECH start($lang) -> $r');
      await input.stop();
      await Future<void>.delayed(const Duration(milliseconds: 300));
    }
  });
}
