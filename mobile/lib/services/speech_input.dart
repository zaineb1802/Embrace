import 'package:speech_to_text/speech_to_text.dart' as stt;

/// Result of trying to start listening.
enum SpeechStart { listening, unavailable, languageMissing }

/// Speech-to-text for the chat box. Android uses the system speech recognizer (on many
/// phones this is Google's service, which may process audio online); Windows uses the
/// built-in Windows speech recognition. Recognised text is only put in the text box: the
/// child reviews it and presses Send, and it goes through the same safety checks as typing.
abstract class SpeechInput {
  Future<SpeechStart> start({
    required String lang,
    required void Function(String text, bool isFinal) onResult,
    required void Function() onDone,
  });
  Future<void> stop();
}

class DeviceSpeechInput implements SpeechInput {
  final stt.SpeechToText _stt = stt.SpeechToText();
  bool? _ready;
  void Function()? _onDone;

  Future<bool> _init() async {
    if (_ready == true) return true;
    try {
      _ready = await _stt.initialize(
        onStatus: (status) {
          if (status == stt.SpeechToText.doneStatus ||
              status == stt.SpeechToText.notListeningStatus) {
            _onDone?.call();
          }
        },
        onError: (_) => _onDone?.call(),
      );
    } catch (_) {
      _ready =
          false; // no microphone, permission denied or no recognizer installed
    }
    return _ready!;
  }

  @override
  Future<SpeechStart> start({
    required String lang,
    required void Function(String text, bool isFinal) onResult,
    required void Function() onDone,
  }) async {
    if (!await _init()) return SpeechStart.unavailable;
    _onDone = onDone;
    lang = lang == 'ar' ? 'ar' : 'en'; // the app supports English and Arabic only
    String? localeId;
    try {
      final locales = await _stt.locales();
      final match = locales.where(
        (l) =>
            l.localeId
                .toLowerCase()
                .replaceAll('-', '_')
                .startsWith('${lang}_') ||
            l.localeId == lang,
      );
      if (match.isNotEmpty) {
        localeId = match.first.localeId;
      } else if (locales.isNotEmpty) {
        // Never fall back to another language's recognizer: a French recognizer turns English
        // speech into nonsense. (Empty list = device does not report languages: use its default.)
        return SpeechStart.languageMissing;
      }
    } catch (_) {
      /* fall back to the system default language */
    }
    try {
      await _stt.listen(
        onResult: (r) => onResult(r.recognizedWords, r.finalResult),
        listenOptions: stt.SpeechListenOptions(
          localeId: localeId,
          listenFor: const Duration(seconds: 30),
          pauseFor: const Duration(seconds: 4),
          partialResults: true,
          cancelOnError: true,
        ),
      );
    } catch (_) {
      // e.g. Windows: no speech recognizer installed for this language
      return SpeechStart.languageMissing;
    }
    return SpeechStart.listening;
  }

  @override
  Future<void> stop() async {
    try {
      await _stt.stop();
    } catch (_) {}
  }
}
