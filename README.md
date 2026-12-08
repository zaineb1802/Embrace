# Embrace

Embrace is a **supervised** companion app for autistic children and their caregivers. A child can name a feeling with picture cards, talk with a short, warm, personalised "Buddy", use a calm/breathing space, practise social stories, and is guided to a **trusted adult** whenever something sounds unsafe. Caregivers manage the child's profile, consent and data, receive safety alerts, and configure notifications. English and Arabic (RTL) are supported.

> Embrace does **not** diagnose, provide therapy, or replace caregivers, teachers or professionals. Safety alerts are an automated support signal and can be wrong in both directions. Arabic content is a draft that needs native-speaker review; the knowledge base needs specialist review before any pilot.

## Repository

| Path | What |
|---|---|
| [`mobile/`](mobile/) | **Flutter app** — one codebase for Android phones (primary) and Windows laptops (review/demo). Riverpod state. |
| [`backend/`](backend/) | **FastAPI backend** — safety pipeline, memory, RAG, auth/roles, alerts, Alembic migrations, tests. |
| [`docs/`](docs/) | [architecture](docs/architecture.md) · [rag-memory](docs/rag-memory.md) · [safety-model](docs/safety-model.md) · [deployment](docs/deployment.md) · [testing](docs/testing.md) · [production-plan](docs/production-plan.md) |
| [`docker-compose.yml`](docker-compose.yml) | PostgreSQL 16 + pgvector and the backend |
| [`.env.example`](.env.example) | Every configuration key |
| `frontend/`, `shared/`, `tests/` | Legacy MVP web prototype (reference only) |
| [`PRODUCTION_CONTEXT.md`](PRODUCTION_CONTEXT.md) | Working notes from the conversion |

## Quick start

**1. Configure** (once)

```bash
copy .env.example .env      # macOS/Linux: cp .env.example .env
# add a free LLM key (GEMINI_API_KEY, GROQ_API_KEY or OPENROUTER_API_KEY) and a JWT_SECRET
```

Without any LLM key the app still works: chat uses curated fallback replies and safety uses rules + classifier.

**2. Backend — one command**

```bash
docker compose up --build             # http://localhost:8000  (migrations + seed run automatically)
```

No Docker? See [deployment.md §3](docs/deployment.md#3-backend--without-docker-windows-sqlite) (venv + `alembic upgrade head` + `python -m scripts.seed` + `uvicorn app.main:app --host 0.0.0.0 --port 8010`).

**3. App**

```powershell
cd mobile
flutter pub get
flutter run -d windows                   # Windows laptop (needs VS C++ workload + Developer Mode)
flutter run                              # Android emulator (backend at http://10.0.2.2:8000)
flutter run --dart-define=API_BASE_URL=http://<laptop-LAN-IP>:8000   # Android phone on the same Wi-Fi
flutter build windows
flutter build apk
```

The server address can also be changed inside the app: **Settings → Server address**.

**4. First use**

1. "I am a grown-up" → create a caregiver account.
2. **Add child profile**: nickname, age group, language, communication style, sensory preferences, triggers, calming activities, trusted adults, emergency number, and consent (profile consent is required; memory consent is optional).
3. **Start child mode on this device** — the caregiver session is removed; leaving child mode ("Grown-ups") requires signing in again.

## Tests

```bash
cd backend && .venv\Scripts\python -m pytest -q          # backend unit + API + authorisation + safety tests
cd backend && .venv\Scripts\python -m scripts.eval_safety   # safety eval set → docs/safety-eval-results.json
cd mobile  && flutter analyze && flutter test              # Flutter widget tests (phone/Windows layouts, RTL, flows)
```

Results and what they do and do not show: [docs/testing.md](docs/testing.md).

## Security and privacy at a glance

- Caregivers see only their own children; child tokens are limited to one profile and are revocable.
- Raw chat transcripts are never stored. Long-term memory and check-ins are stored only with caregiver consent and can be reviewed, exported and deleted in the app.
- Alerts keep a redacted, truncated excerpt and a SHA-256 of the message; logs never contain message text.
- Child messages (and the nickname, for chat) are sent to the configured LLM provider. Review the provider's terms before real use.
- Secrets live only in `.env` (git-ignored).
