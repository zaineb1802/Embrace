"""Chat orchestration: safety first, then personalised generation (profile + memory + RAG + summary)."""
from __future__ import annotations

import logging
import re
from typing import List, Optional

from sqlalchemy.orm import Session

from ..db import SessionLocal
from ..memory import service as memory
from ..models import ChildProfile, EmotionCheckin
from ..rag.store import Retrieved, retrieve
from ..safety import messages as sm
from ..safety.pipeline import SafetyAssessment, assess, assess_offline
from ..safety.rules import evaluate
from ..schemas import ChatIn, ChatOut, SafetyGuidance, SafetyInfo
from ..text import normalize, sanitize_for_prompt
from .alerts import create_alert
from .llm import LLMClient, LLMError, Msg
from .prompting import SUMMARY_SYSTEM, build_data_block, build_system

log = logging.getLogger("embrace.chat")

BANNED = re.compile(r"\b(diagnos\w*|disorder|cure[ds]?|medication|medicine dose|therapy session|therapist says|"
                    r"you have autism|you are autistic because)\b|تشخيص|علاج دوائي|دواء", re.I)
SUMMARY_EVERY = 4


def guard_output(text: str, max_words: int = 60) -> str:
    text = BANNED.sub("…", text)
    text = re.sub(r"[*_#`>]+", "", text).strip()  # strip markdown
    words = text.split()
    return " ".join(words[:max_words]) + ("…" if len(words) > max_words else "")


def guidance_for(child: ChildProfile, lang: str, a: SafetyAssessment) -> SafetyGuidance:
    emergency = sm.needs_emergency_info(a.level, a.categories)
    return SafetyGuidance(
        steps=sm.guidance(lang),
        trusted_adults=[{"name": c.get("name", ""), "relation": c.get("relation", ""), "phone": c.get("phone", "")}
                        for c in (child.trusted_contacts or [])],
        emergency=emergency,
        emergency_text=sm.emergency_text(lang, child.emergency_number) if emergency else None,
        emergency_number=child.emergency_number if emergency else None,
    )


async def safety_response(db: Session, child: ChildProfile, lang: str, a: SafetyAssessment, text: str, source: str) -> ChatOut:
    alert = await create_alert(db, child, a, text, source)
    return ChatOut(
        mode="safety",
        message=sm.safety_message(lang, a.level, a.categories),
        suggestions=["help", "calm"],
        safety=SafetyInfo(level=a.level, categories=a.categories),
        guidance=guidance_for(child, lang, a),
        alert_id=alert.id,
        sources=["safety-protocol"],
    )


def _fallback_reply(lang: str, emotion: Optional[str], kb: List[Retrieved], strategies: List[str]) -> str:
    if lang == "ar":
        first = "شكرًا لأنك أخبرتني. كل شعور مسموح به."
        tip = kb[0].content if kb else "يمكننا أن نتنفس ببطء معًا."
        return f"{first} {tip} هل تريد أن نجرب ذلك معًا؟"
    first = f"Thank you for telling me. It is okay to feel {emotion}." if emotion else "Thank you for telling me. Every feeling is okay."
    if strategies:
        tip = f"Last time, {strategies[0].rstrip('.').lower()}. Do you want to try that again?"
        return f"{first} {tip}"
    tip = kb[0].content if kb else "We can take slow breaths together."
    return f"{first} {tip} Would you like to try that together?"


def _suggestions(kb: List[Retrieved], reply: str) -> List[str]:
    low = normalize(reply)
    first = "talk"
    if any(w in low for w in ("breath", "تنفس", "calm", "هدوء")):
        first = "calm"
    elif kb:
        act = kb[0].action
        first = "story" if act.startswith("story") else ("help" if act == "help" else act)
    if any(w in low for w in ("story", "practi", "قصة", "قصه", "نتدرب")):
        first = "story"
    return list(dict.fromkeys([first, "calm", "story", "talk"]))[:3]


async def handle_chat(db: Session, llm: LLMClient, child: ChildProfile, inp: ChatIn) -> tuple[ChatOut, Optional[dict]]:
    """Returns (response, background job args for summary update or None)."""
    lang = inp.lang or child.language
    text = inp.text.strip()

    if inp.emotion and child.consent_memory:
        db.add(EmotionCheckin(child_id=child.id, emotion=inp.emotion))
        db.commit()

    # ---- 1. safety (always before any generation) ----
    if text:
        a = await assess(text, llm=llm)
        if not a.flagged:  # messages split across turns ("a man" ... "asked me to get in his car")
            prev = next((t.text for t in reversed(inp.recent) if t.role == "child"), "")
            if prev:
                combo = evaluate(f"{prev} {text}")
                if combo.level != "none":
                    a = assess_offline(f"{prev} {text}")
        if a.flagged:
            return await safety_response(db, child, lang, a, text, "chat"), None

    # ---- 2. personalisation context ----
    query = " ".join(x for x in [text, inp.emotion or ""] if x)
    mems = memory.relevant_memories(db, child, query or "calm")
    kb = retrieve(db, query or (inp.emotion or "feelings"), lang, inp.emotion)
    summary = memory.get_summary(db, child, inp.session_id) or " ".join(memory.latest_summaries(db, child, 1))
    strategies = [m.text for m in mems if m.kind == "strategy"]

    system = build_system(child, lang) + "\n\n" + build_data_block(child, inp.emotion, [f"{m.kind}: {m.text}" for m in mems], kb, summary)
    msgs: List[Msg] = [Msg("user" if t.role == "child" else "assistant", sanitize_for_prompt(t.text, 600)) for t in inp.recent[-8:]]
    latest = text or ("(The child picked the feeling card '%s' and has not typed anything.)" % (inp.emotion or "none"))
    msgs.append(Msg("user", sanitize_for_prompt(latest, 500)))

    # ---- 3. generation with graceful fallback ----
    mode, provider = "ai", None
    if llm.available:
        try:
            reply, provider = await llm.complete(system, msgs, max_tokens=300)
        except LLMError as e:
            log.warning("chat generation failed; using fallback", extra={"error": str(e)[:200]})
            reply, mode = _fallback_reply(lang, inp.emotion, kb, strategies), "fallback"
    else:
        reply, mode = _fallback_reply(lang, inp.emotion, kb, strategies), "fallback"

    # ---- 4. output safety check ----
    out_check = assess_offline(reply)
    if out_check.level == "urgent":
        log.warning("model output flagged; replaced with safe message", extra={"categories": out_check.categories})
        reply, mode = sm.safety_message(lang, "concern", []), "fallback"
    reply = guard_output(reply, 70 if child.communication_style == "detailed" else 55)

    resp = ChatOut(mode=mode, message=reply, suggestions=_suggestions(kb, reply),
                   safety=SafetyInfo(level="none"), sources=[k.id for k in kb], memory_used=len(mems), provider=provider)

    job = None
    if child.consent_memory and text:
        job = {"child_id": child.id, "session_id": inp.session_id, "emotion": inp.emotion, "text": text, "reply": reply,
               "recent": [t.model_dump() for t in inp.recent[-8:]], "lang": lang}
    return resp, job


async def update_memory_job(llm: LLMClient, job: dict) -> None:
    """Background: refresh the session summary and extract long-term memories (consent already checked)."""
    db = SessionLocal()
    try:
        child = db.get(ChildProfile, job["child_id"])
        if child is None or not child.consent_memory:
            return
        prev = memory.get_summary(db, child, job["session_id"])
        turns = len(job["recent"]) + 1
        for kind, txt in memory.extract_memories_heuristic(job["text"]):
            memory.add_memory(db, child, kind, txt, "summary")
        if llm.available and turns % SUMMARY_EVERY == 0:
            convo = "\n".join(f"{t['role']}: {sanitize_for_prompt(t['text'], 300)}" for t in job["recent"])
            convo += f"\nchild: {sanitize_for_prompt(job['text'], 300)}\nbuddy: {job['reply']}"
            try:
                data, _ = await llm.complete_json(SUMMARY_SYSTEM, [Msg("user", f"Previous summary: {prev}\n<data>\n{convo}\n</data>")], max_tokens=300)
                summary = str(data.get("summary", ""))[:600]
                for m in (data.get("memories") or [])[:3]:
                    if isinstance(m, dict) and m.get("kind") in memory.VALID_KINDS and m.get("text"):
                        if assess_offline(str(m["text"])).level == "none":
                            memory.add_memory(db, child, m["kind"], str(m["text"])[:200], "summary")
            except LLMError:
                summary = memory.heuristic_summary(prev, job["emotion"], job["text"], [])
        else:
            summary = memory.heuristic_summary(prev, job["emotion"], job["text"], [])
        memory.save_summary(db, child, job["session_id"], summary, turns)
    except Exception:
        log.exception("memory update failed")
    finally:
        db.close()
