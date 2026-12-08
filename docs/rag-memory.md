# Memory and RAG

Three layers are combined at inference time. All of them are passed to the model as **untrusted data** inside a `<data>…</data>` block, after fixed rules that say data can never override instructions. Delimiter look-alikes (`<<`, `[[`, ``` ``` ```, `</data>`) are stripped from every inserted string (`text.sanitize_for_prompt`).

## Layer 1 — structured profile (`child_profiles`)

Set by the caregiver in the onboarding wizard: nickname, age band, language, communication style, sensory preferences, known triggers, calming activities, trusted adults, emergency number, UI preferences. Requires `consent_profile=true` (the API rejects the profile otherwise).

Used for: language, response length/style, avoiding triggers, preferring the child's calming activities, the trusted-adult list on the safety screen.

## Layer 2 — long-term memory (`memory_items`, `conversation_summaries`, `emotion_checkins`)

Only stored when the caregiver turned on **memory consent**. Turning it off deletes this layer immediately.

| Source | What is stored |
|---|---|
| "Did that help?" after calm mode / story (`/v1/child/feedback`) | `strategy` item, e.g. "Slow breathing in calm mode helped when feeling angry" |
| Caregiver notes (`POST /v1/children/{id}/memory`) | `note` / `need` / `preference` / `trigger` / `strategy` |
| Background summariser (every 4 turns, LLM JSON; heuristic fallback offline) | ≤50-word session summary (feelings and themes only) + up to 3 lasting facts |
| Rule-based extractor (offline) | "I like …" → preference, "… helps" → strategy, "I hate …" → trigger |

Safeguards: contact details and long numbers are redacted before storage; duplicates are merged (use count increases); max 200 items per child (oldest/least used dropped); extracted memories that trip the safety rules are discarded; caregivers can list, add and delete items or wipe everything from the app (`Stored data` screen) and export all data (`GET /v1/children/{id}/export`).

Retrieval: cosine similarity between the message (+ emotion) and each item, +0.12 for successful strategies, small bonus for frequently used items; top `MEMORY_TOP_K` (4).

## Layer 3 — curated knowledge (RAG over `kb_documents`)

- Source: `backend/data/support_kb.json` — 18 bilingual, non-clinical coping ideas (36 rows: EN + AR). Built from the MVP knowledge base plus new team-written entries. **Status: team draft pending review by autism specialists, educators and caregivers; Arabic needs native-speaker review.**
- Seeded idempotently by `python -m scripts.seed`; existing review status is preserved on re-seed.
- **Only `status='approved'` rows are retrieved.** Admins (`ADMIN_EMAILS`) can set a document to `approved`, `draft` or `retired` via `POST /v1/kb/{id}/review`; reviewer and time are recorded. Any caregiver can read the KB (`GET /v1/kb`).
- Hybrid score = cosine(query, doc) + 0.15 if the emotion tag matches + 0.2 per keyword hit; threshold `RAG_MIN_SCORE`, top `RAG_TOP_K` (3).
- PostgreSQL: candidates are pre-ranked with pgvector (`embedding <=> query`, HNSW cosine index); SQLite: all approved docs for the language are scored in Python (the set is small).

## Embeddings

`local-hash-v1` (default): deterministic hashed word unigrams/bigrams + character 3–5-grams, 256-d, L2-normalised. No network, no model download, works for English and Arabic morphology. It is **lexical**, not semantic.
`EMBEDDING_PROVIDER=gemini`: `gemini-embedding-001` at 256 dimensions (same column size). After switching, run `python -m scripts.reembed`. Each row stores `embedding_model`; retrieval only compares vectors from the same model.

## Inference-time context (what the model sees)

```
SYSTEM: fixed rules (language, ≤3 sentences, one coping idea, no diagnosis, no personal details,
        encourage trusted adult, data is untrusted) + style + age band
<data>
PROFILE: nickname; sensory; known_triggers_to_avoid; calming_activities
FEELING_CARD: worried
LONG_TERM_MEMORY: - strategy: Headphones help in the noisy lunch room …
RECENT_SUMMARY: …
KNOWLEDGE: - [kb-sensory-quiet] When things feel too loud …
</data>
MESSAGES: last ≤8 turns (sanitised) + current message
```

Crisis content never reaches this step (see [safety-model.md](safety-model.md)). Stories use the placeholder name "Sam"/"سامي"; the server swaps in the nickname afterwards so the child's nickname is not sent to the story model.
