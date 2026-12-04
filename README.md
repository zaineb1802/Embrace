# Embrace — MVP prototype (ATSN'26 Phase II)

Embrace is an AI-powered emotional support companion prototype for autistic children. A child can name a feeling with large picture cards, get a short, kind, grounded reply, use a calm/breathing space, practise a personalised social story, and is guided to a **trusted adult** when they mention bullying, danger or serious distress. English and Arabic (RTL) are supported.

**One mode:** every reply and story is written by AI (Google Gemini) through the small FastAPI server in `backend`. It needs a Gemini API key. Safety words (danger, bullying) are still checked instantly on the device, before anything is sent.

> Demo prototype only. It does not diagnose, collect real child data, or replace caregivers, educators, therapists or clinicians. Arabic text is a draft that needs native-speaker review.

## Status (verified 2026-12-03, mobile redesign re-verified 2026-12-04)

| Check | Result |
|---|---|
| Production build (`vite build`) | ✅ passes |
| On-device safety tests (`npm test`) | ✅ 4/4 (2026-12-04) |
| Backend tests (`python -m pytest -q`) | ✅ 7/7, Gemini replaced by a fake (2026-12-04) |
| End-to-end browser test at 375×812 (`node tests/e2e-smoke.cjs`) | ✅ 15/15 checks, 0 console errors, all touch targets ≥ 44px. Ran against the real backend with Gemini replaced by a fake, so it does not test real AI answers (2026-12-04) |
| Automated accessibility scan (axe-core, WCAG 2 A/AA rules, 8 screens) | ✅ 0 violations reported* (2026-12-04) |

\*Automated scans catch only part of accessibility issues. Manual screen-reader testing and testing with autistic children, caregivers and specialists is still required.

## Mobile redesign (2026-12-04)

The existing React + Vite frontend in `frontend` was reworked as a mobile-first app (375 × 812 reference) instead of starting a new Expo app.

- Seven screens: welcome with the character, emotion selector with large shape cards, companion chat, calm breathing, social-story practice, trusted-adult safety screen, settings (sound, read aloud, reduced motion, low stimulation, bigger text, Arabic/RTL).
- Character poses: `frontend/public/mascot/*.webp`, cropped from `../3D shape.jpg`.
- Design tokens: `../design/figma-tokens.json` → generated `frontend/src/tokens.css`. Notes and missing inputs: `../design/figma-notes.md`.
- Figma: not synced yet (no file key was provided). Old interface colours are preserved in the tokens.
- Screenshots at 375 × 812 (emulated in Chromium, not tested on a real phone): `../design/screenshots-mobile/`.

### Sync design tokens from Figma

Run from the `embrace` folder (one level above this one):

```bash
cd ..
copy .env.example .env          # macOS/Linux: cp .env.example .env  — then add FIGMA_FILE_KEY and FIGMA_ACCESS_TOKEN
node scripts/sync-figma-tokens.mjs            # fetch from Figma, update design/figma-tokens.json and mvp/frontend/src/tokens.css
node scripts/sync-figma-tokens.mjs --css-only # no network: rebuild tokens.css from the cached JSON
```

Never commit `.env` or a Figma token.

## Run Embrace (two terminals)

Needs **Node.js 20+**, **Python 3.10+** and a **Gemini API key** (free from https://aistudio.google.com/apikey).

**Terminal 1: the AI server** (first time only: create the venv, install, add the key)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # macOS/Linux: cp .env.example .env
# open backend/.env and paste your key after GEMINI_API_KEY=   (never commit .env)
uvicorn app:app --port 8000
```

If the key is missing, the server stops at once and says so. Next time you only need `.venv\Scripts\activate` and `uvicorn app:app --port 8000`.

**Terminal 2: the app**

```bash
cd frontend
npm install                       # first time only
npm run dev                       # open http://localhost:5173 (phone view in your browser; add -- --host to open it from a phone on the same Wi-Fi)
```

The app reaches the server through `/api` (forwarded by `vite.config.js`), so no frontend settings are needed. If the server is not running, the app shows a notice for the adult and the chat says it cannot think right now, with **Try again**, **Breathe with me** and **Get help** buttons.

**If the chat says it cannot reach Gemini:** run `python check_gemini.py` in `backend` (venv active). It prints whether your key and network work and how long one reply takes. A timeout usually means a slow network or a firewall/VPN blocking `generativelanguage.googleapis.com`; you can raise `GEMINI_TIMEOUT` in `backend/.env`. An "HTTP 400/403" means the key or model name is wrong.

Production-style run (what the screenshots use): `npm run build` then `npm run preview` (http://localhost:4173). Run `npm run build` again after every change.

**Tests**

```bash
cd frontend && npm test               # on-device safety layer
cd backend && python -m pytest -q     # backend (Gemini replaced by a fake, no key or network needed)
```

## Optional: end-to-end test + screenshots

```bash
# start the AI server first (Terminal 1 above), then:
cd frontend && npm run build && npm run preview     # keep running
# in another terminal, from this folder (mvp):
npm install --prefix frontend playwright && npx --prefix frontend playwright install chromium
node tests/e2e-smoke.cjs http://localhost:4173      # mobile 375x812 checks + screenshots into ../design/screenshots-mobile
```

With a real Gemini key the wording changes from run to run, so text checks such as "reply mentions quiet/break" can occasionally fail even when the app works.

## Manual test steps (2 minutes)

1. Welcome screen shows the character, a large **How do I feel?** card and three tiles. Press **Tab** — a thick blue focus ring is visible; **Enter** opens a tile.
2. **How do I feel?** → pick **Too much** → chip **It is too loud** → **Next**. The AI replies briefly, validates the feeling and suggests a coping idea from the knowledge base ("Grounded in: kb-sensory-quiet…"). Type `yes` or tell it more: it remembers the conversation on this screen.
3. **Breathe with me** → circle (with the character) grows/shrinks with "Breathe in… / Breathe out…" and a count. Turn on **Settings (gear) → Reduce motion**: the circle stops moving but the text keeps guiding.
4. Home → **Practice a story** → **Joining a game**, name "Lina" → **Make my story** (the AI writes it) → read the pages → practice question gives gentle feedback.
5. Home → **How do I feel?** → **Sad** → **Someone was unkind to me** → **Next**. A coral safety message tells the child to tell a trusted adult. Type `a boy hit me` → **Send** → urgent message. **Show this to an adult** opens the adult card.
6. Click **العربية**: layout flips to right-to-left and all text is Arabic. Repeat step 2 in Arabic.
7. **Settings (gear)** → **Low stimulation** mutes colours; **Bigger text** enlarges type; **Sound** off hides all Read aloud buttons; **Read replies aloud** (off by default) uses the browser voice if available.

## Architecture

```
Child input: emotion card · picture chips · text · (optional voice via Web Speech API)
      │
      ▼
1. Safety layer        shared/safety-lexicon.json  (EN + AR, runs first in the browser, can override all)
      │   └─ bullying / danger / distress ─► trusted-adult message + adult card (no network)
      ▼
2. Retrieval (RAG-lite) shared/knowledge-base.json  (curated, tagged coping tips, EN + AR)
      ▼
3. Generation          Gemini (backend/app.py), child-safe system prompt + retrieved tips
                       + the conversation so far (kept in the browser, never stored)
      ▼
4. Output guard        length cap, removes diagnostic/medical wording, second safety pass
      ▼
UI: short reply · Read aloud (SpeechSynthesis) · next-step buttons (calm / story / talk / help)
```

Future-ready (not implemented in this MVP): Firebase/PostgreSQL for consented caregiver settings, Whisper speech-to-text, LangGraph orchestration, vector-store RAG with specialist-reviewed content, cloud deployment, optional companion toy.

## Folder map

```
embrace/
  mvp/                 this repository
    frontend/          React + Vite mobile app (src/App.jsx, src/components/*, src/tokens.css, public/mascot/*, src/i18n.js, src/engine/*)
    backend/           FastAPI AI server, required (app.py, test_app.py, .env.example)
    shared/            knowledge-base.json, safety-lexicon.json (used by both)
    tests/             engine.test.mjs (safety unit tests), e2e-smoke.cjs (browser + axe + screenshots)
  deliverables/        Pitch deck, notes, video package, live script, rubric check, evidence brief
  design/              figma-tokens.json, figma-notes.md, screenshots-mobile/
  scripts/             sync-figma-tokens.mjs
```

## Privacy & safety by design

- No accounts, no analytics, no storage of what the child types. Settings live in memory only.
- What the child types and the feeling they pick are sent to Google Gemini to write the reply. Names typed for a story are sent too. Nothing is saved by Embrace. Review Google's data terms for your key before any pilot with children.
- Safety escalation never depends on an API call: it is decided in the browser first.
- The adult card contains a placeholder `[LOCAL EMERGENCY NUMBER]` that must be localised per country before any pilot.
