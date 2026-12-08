# Embrace patch of speech_to_text_windows 1.0.1 (BSD-3, see LICENSE)

Used through `dependency_overrides` in `mobile/pubspec.yaml`. Changes (windows/speech_to_text_windows_plugin.cpp/.h):
- `locales` returns the SAPI recognizers actually installed (the original always claimed en-US/en-GB).
- `listen(localeId)` switches to the recognizer for that language (the original ignored it and used the
  system default, e.g. French on a French Windows, which turns English speech into nonsense).
  Unknown language -> PlatformException LANGUAGE_NOT_INSTALLED.
- Recognized text is JSON-escaped before it is sent to Dart (quotes no longer break the result).
Drop this folder when upstream fixes these.
