# Architecture

Embrace is a **supervised** support app for autistic children and their caregivers. It is not a diagnostic tool, not therapy, and does not replace caregivers, educators or professionals.

```
┌──────────────── Flutter app (mobile/) ────────────────┐        ┌──────────── FastAPI backend (backend/) ────────────┐
│ one codebase → Android (primary) + Windows (demo)     │  HTTPS │ routes/     auth · caregiver · child · system      │
│ ui/        screens (child, caregiver, settings)       │ ─────► │ services/   chat · story · alerts · llm · prompting│
│ state/     Riverpod providers (session, chat, data)   │  JSON  │ safety/     rules → classifier → LLM check         │
│ services/  EmbraceApi (http), storage, local safety   │        │ memory/     long-term memory + session summaries   │
│ models/    plain data classes                         │        │ rag/        embeddings + curated KB retrieval      │
│ l10n/      English + Arabic strings (RTL)             │        │ notifications/  in-app · email · SMS · webhook     │
└───────────────────────────────────────────────────────┘        │ models.py (SQLAlchemy) · migrations/ (Alembic)     │
                                                                 └───────────────┬────────────────────────────────────┘
                                                                                 │
                                                     PostgreSQL 16 + pgvector (Docker)  ·  SQLite (local dev / tests)
```

## Backend layers (`backend/app/`)

| Layer | Files | Responsibility |
|---|---|---|
| Config | `config.py` | All settings from environment / `.env`; refuses to start in production without `JWT_SECRET`. |
| HTTP | `main.py`, `middleware.py` | App factory, CORS, request-id + JSON access logs, body-size limit (64 KB), sliding-window rate limits, validation errors that never echo submitted text. |
| Routes | `routes/*.py` | Thin: validation (`schemas.py`), auth dependency, call a service. |
| Auth / roles | `security.py` | PBKDF2 password hashes, HS256 JWTs. Roles: `caregiver`, `admin`, `child`. Caregivers only see their own children (404 otherwise). Child tokens are scoped to one profile, revocable (`child_token_version`). |
| Services | `services/chat.py`, `story.py`, `alerts.py`, `prompting.py`, `llm.py` | Orchestration, prompt assembly, provider fallback chain (Gemini → Groq → OpenRouter → any OpenAI-compatible). |
| Safety | `safety/` | See [safety-model.md](safety-model.md). Always runs before generation. |
| Memory | `memory/service.py` | See [rag-memory.md](rag-memory.md). Consent-gated. |
| RAG | `rag/` | Embeddings + retrieval over **approved** `kb_documents`. |
| Notifications | `notifications/service.py` | Per-channel status: `sent`, `failed`, `not_configured`, `disabled`, `below_min_level`. |
| Data | `models.py`, `db.py`, `migrations/` | SQLAlchemy 2 models; portable `EmbeddingType` = pgvector `vector(256)` on PostgreSQL, JSON on SQLite. |

### Chat request flow (`POST /v1/chat`, child token)

1. Validate (≤500 chars text, ≤10 recent turns, session id pattern).
2. **Safety pipeline** on the message (and, if clean, rules on previous + current child turn to catch split messages).
3. If flagged → fixed supportive message + trusted-adult guidance + emergency number when appropriate, **caregiver alert** created and delivered, audit row written. **No RAG, no LLM generation.**
4. Otherwise build context: structured profile + relevant long-term memories + top-k approved KB docs + session summary, all inside a `<data>` block marked untrusted.
5. Generate with the provider chain; on any provider error use a curated fallback reply (memory/KB based).
6. Output check (rules + classifier) and guard (no diagnosis/medication words, no markdown, word cap).
7. Background task (only with memory consent): update session summary and extract memory items.

### Data model (migration `0001_initial`)

`caregivers`, `child_profiles` (preferences, triggers, calming activities, trusted contacts, consent flags), `memory_items` (+embedding), `conversation_summaries`, `emotion_checkins`, `kb_documents` (+embedding, review status), `safety_alerts` (level, categories, detector summary, redacted excerpt, SHA-256 of text, deliveries), `notification_settings`, `audit_log` (no content).

**Raw chat transcripts are never stored.**

## Flutter app (`mobile/`)

- **State:** Riverpod 3 only (`Notifier`, `FutureProvider`). No other state library.
- **Navigation:** `MaterialApp.home` switches on session (start → caregiver dashboard → child mode); screens use `Navigator.push`.
- **Adaptive layout:** `core/responsive.dart` (`PageBody` = SafeArea + centred max-width + window padding + scrolling; `cardColumnsFor` 3/4/5 columns). Caregiver dashboard uses `NavigationBar` on phones and `NavigationRail` on wide windows. Escape pops a route; Enter sends chat messages.
- **Localisation:** `l10n/strings.dart` (EN/AR maps) + `GlobalMaterialLocalizations.delegates` from `material_ui` for RTL and Material strings. Direction-aware widgets (`AlignmentDirectional`, `EdgeInsetsDirectional`).
- **Plugins (all support Android and Windows):** `flutter_riverpod`, `http`, `shared_preferences`, `flutter_secure_storage`, `url_launcher`, `speech_to_text` (Android system recognizer; Windows built-in speech recognition).
- **Voice input:** the chat microphone only fills the text box; the child reviews and presses Send, so speech goes through the same safety pipeline as typing. Caregivers can turn it off per child (`ui_preferences.voice_input`). On Android the system recognizer may process audio online (often Google). Windows speech recognition has no Arabic, so in Arabic the app tells the child to type.
- **Child gender (optional, default "prefer not to say"):** used only for story pronouns/placeholder names and gendered Arabic grammar in replies.
- **Windows-safe fallbacks:** no push-notification plugin is used; caregiver alerts arrive by polling every 30 s on both platforms, plus server-side email/SMS/webhook. `tel:` links fall back to showing the number when no dialler exists (Windows).
- **API base URL:** `--dart-define=API_BASE_URL=…` at build time, editable in Settings at runtime (persisted). Defaults: Android emulator `http://10.0.2.2:8000`, Windows `http://127.0.0.1:8000`.
- **Offline safety net:** if the server is unreachable, `services/local_safety.dart` still routes dangerous text to the help screen (no alert can be sent; the screen says so).

The legacy React web prototype (`frontend/`) is kept only as a design reference and is not part of the production system.
