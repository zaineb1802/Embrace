# Production plan

Status of the conversion from the ATSN'26 MVP (React web app + single-file FastAPI) to a Flutter + FastAPI system. Dates are 2026-12-08.

## What changed

| Area | MVP | Now |
|---|---|---|
| Client | React/Vite web app | Flutter app (`mobile/`), one codebase for Android (primary) and Windows (review/demo); legacy web app kept only as reference |
| State | React state | Riverpod 3 |
| Backend | `backend/app.py` (one file) | Layered package `backend/app/` (routes, services, safety, memory, rag, notifications) |
| Data | none (stateless) | SQLAlchemy + Alembic; PostgreSQL + pgvector in Docker, SQLite locally |
| Users | none | Caregiver accounts (JWT), child device tokens scoped to one profile, admin reviewers |
| Personalisation | emotion card + keyword KB | profile + consented long-term memory + curated RAG + session summary |
| Safety | lexicon substring match | rules (EN/AR, context-aware) + similarity classifier + structured LLM check, conservative combination, caregiver alerts, audit |
| Alerts | on-screen only | in-app (polled), email (SMTP), SMS (Twilio), webhook (e.g. ntfy push) with explicit per-channel status |
| LLM | Gemini only | Gemini → Groq → OpenRouter → any OpenAI-compatible, graceful fallback |
| Ops | manual | env config, structured JSON logs, health checks, rate limits, body limits, Docker Compose |

## Done and verified (see [testing.md](testing.md) for evidence)

- Backend unit + integration tests, authorisation tests, safety evaluation set.
- Migrations up/down/up on SQLite; migrations + seed + full API scenario on PostgreSQL 16 + pgvector in Docker.
- Flutter `analyze` clean; widget tests for core screens, phone vs Windows layouts, Arabic RTL, safety flow, caregiver flows.

## Not yet verified on this machine (tooling missing)

- `flutter run -d windows` / `flutter build windows`: needs Windows Developer Mode and the Visual Studio "Desktop development with C++" workload (Windows SDK + CMake).
- `flutter run` / `flutter build apk`: needs Android SDK + JDK.

## Before a real pilot

1. Specialist review of the knowledge base, safety messages and the safety test set; native Arabic review (strings, lexicon, KB).
2. Safety: expand the evaluation set with real (consented, anonymised) phrasing from children and caregivers, measure per-category recall with the LLM stage on, and set an on-call process for urgent alerts. Alerts are a support signal and can be wrong.
3. Legal/privacy: DPIA, parental-consent wording, retention periods, LLM provider data-processing terms, regional emergency numbers.
4. Infra: TLS, managed Postgres with backups, shared rate limiter, release signing for Android, crash reporting without content.
5. Accessibility testing with autistic children, caregivers and specialists (screen readers, sensory settings).

## Non-goals

Embrace does not diagnose, provide therapy, or replace caregivers, educators or clinicians. No metric in this repository is a clinical or validated measure.
