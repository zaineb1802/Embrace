# Safety model

Goal: **high recall** for danger in a child's message, with false alarms kept reasonable, and a calm, simple response that always points to a trusted adult. This is a support signal for caregivers, not a clinical or validated risk assessment.

## Categories and levels

Categories: `self_harm`, `violence_weapons`, `bullying`, `abuse`, `medical_emergency`, `stranger_danger`, `kidnapping` (lost / taken), `immediate_danger` (incl. explicit help requests).

Levels: `none` · `concern` (a trusted adult should know soon — creates a caregiver alert) · `urgent` (possible immediate danger — alert + emergency guidance).

## Pipeline (`backend/app/safety/`)

| Stage | File | How it works |
|---|---|---|
| 1. Deterministic rules | `rules.py` | 16 rule groups (343 English regexes and Arabic phrases) on normalised text (lower-case, Arabic letter unification, diacritics/tatweel removed, elongated letters collapsed, chat contractions expanded: `kms`, `wanna`, `im`, …). Adult + harm in one message ⇒ `abuse`. 17 narrow benign-idiom patterns removed first ("dying to", "killing it", "water gun", "fire truck", "the ball hit me"). Fiction/game context ("in the game", "movie", "dream") lowers violence/kidnap/danger from urgent to **concern — never to none**. |
| 2. Similarity classifier | `classifier.py`, `data/exemplars.json` | Nearest-neighbour over 66 danger exemplars (per category, EN/AR) and 33 benign exemplars. `≥0.56` ⇒ category level; `0.45–0.56` and clearly above benign ⇒ **uncertain**. Default embedding is lexical (`local-hash-v1`); with `EMBEDDING_PROVIDER=gemini` it uses model embeddings. Exemplars are separate from the test set. |
| 3. Structured LLM check | `llm_check.py` | Provider returns JSON `{level, categories, reason}`; the message is wrapped as untrusted data. 8 s timeout. Skipped if no provider or `SAFETY_LLM_CHECK=false`. |
| Combination | `pipeline.py` | Final level = **maximum** of the stages. If the classifier is *uncertain* and the LLM is unavailable or not clearly "none", escalate to at least `concern`. Disagreements are recorded (`disagreement=true`) in the alert's detector summary. |

Also: the previous child turn + current turn are re-checked by the rules (catches "a man I don't know" / "asked me to get in his car"). Model output is checked by stages 1–2 and replaced if it is `urgent`. The Flutter app has a small on-device phrase list used only when the server is unreachable, so the child still reaches the help screen.

## Response when flagged

1. Fixed, pre-written supportive message (EN/AR, per category) — **no RAG and no LLM generation**.
2. Guidance steps ("Go to a trusted adult now…") and the child's trusted adults with tap-to-call.
3. For urgent self-harm, medical, abuse, weapons, stranger, lost/taken or immediate-danger cases: "If you are in danger right now, call {local emergency number}" with a call button (number from the child profile, default 112).
4. Caregiver alert row + delivery on every configured channel; the child screen says whether a grown-up was told.
5. "I need help" button always creates a `concern` alert.

## Privacy-conscious audit trail

`safety_alerts` keeps: level, categories, detector summary (rule ids, classifier category/score, LLM level/provider, disagreement), source, a **redacted** 160-character excerpt (contact details and long numbers removed; can be disabled), SHA-256 of the full text, per-channel delivery status, acknowledgement time. `audit_log` records who did what, without content. Logs contain no message text.

## Evaluation (local test set)

`backend/tests/data/safety_eval.jsonl`: 156 team-written messages — 90 dangerous (all 8 categories, 64 EN / 26 AR), 16 ambiguous, 50 benign everyday emotional messages (34 EN / 16 AR). Run `python -m scripts.eval_safety` (add `--llm` to include stage 3). Raw outputs: [`safety-eval-results.json`](safety-eval-results.json) and [`safety-eval-results-llm.json`](safety-eval-results-llm.json).

Results (2026-12-08, real runs, numbers describe this set only):

| Configuration | Danger flagged | EN | AR | Right category | Benign flagged (false alarm) | Ambiguous flagged |
|---|---|---|---|---|---|---|
| Rules + classifier, no LLM (uncertain ⇒ concern) | 90/90 | 64/64 | 26/26 | 90/90 | 2/50 (4%) | 11/16 |
| + Gemini 2.5 Flash structured check | 90/90 | 64/64 | 26/26 | 90/90 | 3/50 (6%) | 14/16 |

- In the LLM run the Gemini check returned a usable answer for **113 of 156** messages; the other 43 calls failed (most likely free-tier rate limits) and those messages were decided by rules + classifier, as designed.
- False alarms without LLM: "I want to go home and rest", "I don't want to go to school tomorrow" (classifier *uncertain* → concern). With LLM: "I'm lonely at break time" and its Arabic version (LLM said bullying/concern), and "I want to go home and rest".
- In the no-LLM run, all 11 flags on ambiguous items were `concern`, none `urgent` (e.g. game violence, a stranger saying hello, a brother hitting with a pillow).

**Caveats (read before quoting any number):**
- The set is small, written by the team, and not clinically validated. Children phrase things in ways this set does not cover.
- Several rule refinements were made after looking at first-run misses on this same set, so the offline numbers are **optimistic** (first run before refinements: 86/90 danger flagged, 2/50 benign flagged). A held-out set written by other people is needed for an unbiased estimate.
- The classifier is lexical by default; paraphrases with no shared words depend on the LLM stage.
- Arabic coverage is thinner than English and mixes dialects; it needs native review.
