# PRODUCTION_CONTEXT.md

Working notes for the production conversion. Read this before re-scanning the repo.

## Repository facts (inspected 2026-12-08)
- Git repo root: `embrace/mvp/` (outer `embrace/` folder holds pitch/video/design assets, not code).
- Legacy MVP:
  - `frontend/` React + Vite web app (mobile-first). **Legacy reference only** – superseded by `mobile/` (Flutter).
  - `backend/app.py` single-file FastAPI: Gemini via urllib, lexicon safety (`shared/safety-lexicon.json`),
    keyword RAG-lite over `shared/knowledge-base.json` (9 bilingual tips), `/api/respond`, `/api/story`, `/api/health`.
  - `shared/` lexicon + KB JSON (Arabic marked as draft, needs native review). Reused as seed data.
  - Mascot PNGs: `frontend/public/mascot/{calm,cheer,gentle,happy,hello,listen,read}.png` → copied to `mobile/assets/mascot/`.
  - Emotions: happy, calm, sad, angry, worried, scared, overwhelmed ("Too much"), lonely, confused ("Not sure").
  - Story scenarios: join-game, loud-lunch, plans-change. Strategies: breathing, headphones, quiet-corner, squeeze.
- `backend/.env` exists with GEMINI_API_KEY set (never print/commit). `.gitignore` already excludes `.env*`.

## Machine tooling (2026-12-08)
- Python 3.15.2 (system). Node present. Docker Desktop installed but daemon not running at start.
- Flutter: NOT installed originally → cloned stable SDK to `%USERPROFILE%\flutter`.
- VS Build Tools 2026: user added Windows SDK 10.0.26100, CMake and ATL (ATL needed by flutter_secure_storage_windows); Developer Mode ON.
- Android without Android Studio: Temurin JDK 17 in `%LOCALAPPDATA%\Programs\jdk\jdk-17.0.21.1+2`, SDK in `%LOCALAPPDATA%\Android\Sdk`
  (cmdline-tools/latest, platform-tools, platforms;android-36, build-tools;36.0.0, ndk;28.2.13676358, cmake 3.22.1). User env JAVA_HOME/ANDROID_HOME set; `flutter config` points at both.
  New sdkmanager wrapper splits `;` from PowerShell → run it via `cmd /c` with quoted package names (also why Gradle's NDK auto-install failed).

## Decisions
- Flutter app: `mobile/`, Riverpod (flutter_riverpod) only, go_router not used (simple Navigator) to limit deps.
- Plugins limited to ones supporting Android + Windows: `http`, `shared_preferences`, `flutter_secure_storage`, `url_launcher`, `speech_to_text` (7.5; Windows via speech_to_text_windows: this laptop has en-GB/en-US only, no Arabic).
  Flutter 3.50 moved Material to `material_ui`; its `GlobalMaterialLocalizations.delegates` replaces `flutter_localizations`.
  No push plugin: caregiver alerts arrive via polling + server-side email/SMS/webhook (documented fallback).
- Backend: `backend/app/` package (routes / services / memory / rag / safety / notifications), SQLAlchemy 2 + Alembic.
  PostgreSQL + pgvector in Docker; SQLite fallback for local dev/tests (embeddings stored as JSON, cosine in Python).
- LLM providers: Gemini (native REST) + any OpenAI-compatible (Groq/OpenRouter/etc.), chain with graceful fallback.
- Embeddings: local deterministic hashed char-n-gram embedding (no network) by default; provider embeddings optional.
- Legacy `backend/app.py` replaced by `backend/app/main.py`; old `/api/respond` & `/api/story` not kept (Flutter uses `/v1`).

## Verified state (2026-12-08, end of conversion)
- Backend pytest 72 passed; flutter analyze clean; flutter test 25 passed; Windows integration tests 2/2 (child-mode CircularDependencyError found + fixed).
- Docker compose (pgvector) verified on API_PORT=8010 (port 8000 is used by another local project's container).
- Safety eval: 90/90 danger flagged (no LLM and with Gemini); benign FP 2/50 (no LLM), 3/50 (Gemini, 113/156 LLM calls succeeded).
- `flutter build windows --release` OK; exe launched, start screen screenshot-checked; runner clamps window to work area.
- `flutter build apk --debug` OK (app-debug.apk, 166 MB, first build ~14 min + NDK). Not yet run on a device (none connected).

## Changes after first hand-off (2026-12-08)
- Child mode start bug (Riverpod CircularDependencyError) fixed; apiProvider watches only baseUrl.
- Calm screen quiet ideas are tappable guided sheets → feedback `calm:blue_things|squeeze_hands|hum|feet_floor`.
- Chat microphone (speech_to_text), caregiver toggle `ui_preferences.voice_input` (default on).
- `child_profiles.gender` (boy|girl|unspecified, migration 0002) → story placeholder/pronouns + Arabic grammar hint.
- LLM defaults (verified live 2026-12-08): order groq,gemini,openrouter; GROQ_MODEL=openai/gpt-oss-120b (~1-2 s, good Arabic + gendered forms; llama-3.3-70b-versatile was retired → 404); OPENROUTER_MODEL=google/gemma-4-31b-it:free (free models often 429 upstream). Reasoning models get reasoning_effort=low and a larger max_tokens; provider error text is now logged. Gemini key works; fallbacks seen by user were most likely free-tier rate limits/timeouts (2 LLM calls per message; safety check timeout 8 s).
- Windows speech: speech_to_text_windows 1.0.1 ignored localeId and faked en-US/en-GB locales; this laptop only has the fr-FR SAPI recognizer, so English speech came out as French nonsense. Patched copy in mobile/packages (dependency_overrides). Needs Language.Speech en-US capability installed.
