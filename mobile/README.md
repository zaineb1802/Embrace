# Embrace — Flutter app

One codebase for **Android phones** (primary) and **Windows** (laptop review/demo). See the repository [README](../README.md) and [docs/deployment.md](../docs/deployment.md) for setup.

```
lib/
  main.dart, app.dart        bootstrap (ProviderScope), MaterialApp, locale/RTL, text scale, Escape-to-go-back
  core/                      config (API base URL), theme, responsive helpers (PageBody, card columns)
  l10n/strings.dart          English + Arabic strings (Arabic = draft for native review)
  models/                    plain data classes matching backend schemas
  services/                  EmbraceApi (http), token/prefs storage, on-device safety fallback
  state/providers.dart       Riverpod providers: settings, session, API clients, data, chat
  ui/                        start, settings, caregiver/*, child/*, widgets/
test/                        widget tests with a fake backend (phone + Windows sizes, RTL, safety flow)
```

```powershell
flutter pub get
flutter analyze
flutter test
flutter run -d windows --dart-define=API_BASE_URL=http://127.0.0.1:8000
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000      # Android emulator
```
