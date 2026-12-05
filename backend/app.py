"""Embrace backend (FastAPI) - the single AI mode.

Every companion reply and every social story is written by Gemini, guided by a
child-safe system prompt and the curated knowledge base, then checked again.

Pipeline:  safety layer -> retrieval over the curated KB -> Gemini (with the
conversation so far) -> output safety check + length guard.

Setup:  copy .env.example to .env (in this folder) and set GEMINI_API_KEY.
Run:    uvicorn app:app --port 8000   (from mvp/backend)
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import List, Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

try:  # read mvp/backend/.env so the key never has to be typed into the shell
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:  # python-dotenv is in requirements.txt; env vars still work without it
    pass

SHARED = Path(__file__).resolve().parent.parent / "shared"
KB = json.loads((SHARED / "knowledge-base.json").read_text(encoding="utf-8"))
LEX = json.loads((SHARED / "safety-lexicon.json").read_text(encoding="utf-8"))

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
# gemini-2.5-flash answers in about a second; gemini-3.6-flash took 30+ s per reply in testing.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
# Gemini 3 models "think" before answering; for short, gentle replies a low level is
# much faster. Set GEMINI_THINKING= (empty) to use the model's default.
GEMINI_THINKING = os.getenv("GEMINI_THINKING", "low").strip()
GEMINI_TIMEOUT = float(os.getenv("GEMINI_TIMEOUT", "60"))
ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://localhost:4173").split(",") if o.strip()]

if not GEMINI_API_KEY:
    print(
        "[Embrace] Warning: GEMINI_API_KEY is not set in backend/.env. "
        "Running with built-in calm & safety fallbacks until a key is added."
    )

app = FastAPI(title="Embrace API", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGINS,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+)(:\d+)?$",
    allow_methods=["POST", "GET"],
    allow_headers=["Content-Type"],
)


# ---------- helpers ----------
def normalize(text: str) -> str:
    t = (text or "").lower()
    t = re.sub("[إأآا]", "ا", t).replace("ى", "ي")
    t = re.sub("[ً-ْ]", "", t).replace("’", "'")
    return re.sub(r"\s+", " ", t).strip()


def detect_safety(text: str) -> dict:
    t = normalize(text)
    for level in ("urgent", "concern"):
        for w in LEX[level]:
            if normalize(w) in t:
                return {"level": level, "match": w}
    return {"level": "none"}


def retrieve(emotion: Optional[str], text: str, k: int = 3) -> list:
    t = normalize(text)
    scored = []
    for e in KB["entries"]:
        s = 2 if emotion and emotion in e["tags"] else 0
        s += sum(3 for kw in e["keywords"] if t and normalize(kw) in t)
        if s:
            scored.append((s, e))
    return [e for _, e in sorted(scored, key=lambda x: -x[0])[:k]]


BANNED = ["diagnos", "disorder", "cure", "medication", "تشخيص", "علاج", "دواء"]


def guard(text: str, max_words: int = 60) -> str:
    for b in BANNED:
        text = re.sub(b, "…", text, flags=re.I)
    words = text.split()
    return " ".join(words[:max_words]) + ("…" if len(words) > max_words else "")


SYSTEM_PROMPT = """You are Embrace, a gentle companion for autistic children aged about 6-12.
Rules:
- Reply in {lang_name} only, in at most 3 short, literal sentences (max 45 words). No idioms or sarcasm.
- This is an ongoing conversation. Respond to what the child just said. Never repeat a sentence you already said.
- Validate the feeling once, at the start of the conversation or when the child names a new feeling.
- When it helps, offer ONE concrete coping idea taken ONLY from the CONTEXT tips, and do not repeat an idea already given.
- End with one simple question or choice, unless the child said goodbye or thank you.
- If the child answers "yes" or "no", follow up on your last question.
- Never diagnose, never give medical or therapy advice, never claim to replace parents, teachers or professionals.
- If the child mentions being hurt, bullied, unsafe or very upset, tell them to talk to a trusted adult now.
- Do not ask for names, addresses, school names or any personal details.
The feeling card the child picked: {emotion}.
CONTEXT tips:
{context}"""


class GeminiError(Exception):
    pass


def call_gemini(contents: list, system: str, max_tokens: int = 1024, json_mode: bool = False, thinking: Optional[str] = None) -> str:
    """max_tokens covers the model's thinking as well as the answer, so keep it generous."""
    if not GEMINI_API_KEY:
        raise GeminiError("GEMINI_API_KEY is not set in backend/.env")
    thinking = GEMINI_THINKING if thinking is None else thinking
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    config = {"temperature": 0.5, "maxOutputTokens": max_tokens}
    if json_mode:
        config["responseMimeType"] = "application/json"
    if thinking:
        if GEMINI_MODEL.startswith("gemini-2.5"):
            # 2.5 models use a token budget instead of a level; 0 turns thinking off (fastest).
            config["thinkingConfig"] = {"thinkingBudget": 0 if thinking in ("off", "minimal", "low") else -1}
        else:
            config["thinkingConfig"] = {"thinkingLevel": thinking}
    body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents, "generationConfig": config}
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": GEMINI_API_KEY},
    )
    try:
        with urllib.request.urlopen(req, timeout=GEMINI_TIMEOUT) as r:
            data = json.loads(r.read())
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
        if not text:
            raise KeyError("no text")
        return text
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="ignore")[:300]
        if e.code == 400 and thinking and "think" in detail.lower():
            # This model does not accept the thinking setting: try once without it.
            return call_gemini(contents, system, max_tokens, json_mode, thinking="")
        raise GeminiError(f"Gemini returned HTTP {e.code}: {detail}") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise GeminiError(f"Could not reach Gemini within {GEMINI_TIMEOUT:.0f}s: {e}") from e
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        raise GeminiError("Gemini returned an empty or blocked answer") from e


SAFETY_MSG = {
    "en": {
        "concern": "Thank you for telling me. It is not your fault when someone is unkind. Please tell a trusted adult, like a parent, teacher or school counselor.",
        "urgent": "Thank you for telling me. Your safety matters most. Please go to a trusted adult right now and show them this screen.",
    },
    "ar": {
        "concern": "شكرًا لأنك أخبرتني. ليس ذنبك عندما يكون أحد غير لطيف معك. أخبر شخصًا كبيرًا تثق به، مثل أحد والديك أو معلمك.",
        "urgent": "شكرًا لأنك أخبرتني. سلامتك هي الأهم. اذهب الآن إلى شخص كبير تثق به وأرِه هذه الشاشة.",
    },
}

SCENARIOS = {
    "join-game": "joining other children's ball game at break time",
    "loud-lunch": "the school lunch room is too loud",
    "plans-change": "a planned activity is suddenly changed or cancelled",
}


# ---------- API ----------
class Turn(BaseModel):
    role: Literal["child", "buddy"]
    text: str = Field(..., max_length=600)


class RespondIn(BaseModel):
    emotion: Optional[str] = None
    text: str = Field("", max_length=500)
    chips: List[str] = []
    lang: str = "en"
    history: List[Turn] = Field(default_factory=list, max_length=40)


class StoryIn(BaseModel):
    scenario: str = "join-game"
    name: Optional[str] = Field(None, max_length=20)
    feelingLabel: Optional[str] = None
    strategy: str = "breathing"
    lang: str = "en"


@app.get("/api/health")
def health():
    return {"ok": True, "ai_ready": bool(GEMINI_API_KEY), "model": GEMINI_MODEL}


@app.post("/api/respond")
def respond(inp: RespondIn):
    lang = "ar" if inp.lang == "ar" else "en"
    full = " ".join([inp.text, *inp.chips]).strip()
    safety = detect_safety(full)
    if safety["level"] != "none":  # safety always wins, no LLM call
        return {"mode": "safety", "safety": safety, "message": SAFETY_MSG[lang][safety["level"]],
                "suggestions": ["help", "calm"], "sources": ["kb-trusted-adult"]}

    recent = inp.history[-12:]
    hits = retrieve(inp.emotion, " ".join([full, *(t.text for t in recent if t.role == "child")]))
    tips = "\n".join(f"- [{h['id']}] {h['tip'][lang]}" for h in hits) or "- Every feeling is allowed."
    system = SYSTEM_PROMPT.format(
        lang_name="Arabic" if lang == "ar" else "English", emotion=inp.emotion or "not chosen", context=tips
    )
    # Gemini needs the conversation to start with a user turn and alternate roles.
    contents: list = []
    for t in recent:
        role = "user" if t.role == "child" else "model"
        if not contents and role == "model":
            continue
        if contents and contents[-1]["role"] == role:
            contents[-1]["parts"][0]["text"] += "\n" + t.text
        else:
            contents.append({"role": role, "parts": [{"text": t.text}]})
    latest = full or ("(The child picked a feeling card and has not typed anything yet.)")
    if contents and contents[-1]["role"] == "user":
        contents[-1]["parts"][0]["text"] += "\n" + latest
    else:
        contents.append({"role": "user", "parts": [{"text": latest}]})

    if not GEMINI_API_KEY:
        tip = hits[0]["tip"][lang] if hits else ("Every feeling is okay. Would you like to breathe together?" if lang == "en" else "كل شعور مسموح به. هل تريد أن نتنفس معًا؟")
        prefix = "I hear you. " if lang == "en" else "أنا أسمعك. "
        return {
            "mode": "kb-fallback",
            "safety": safety,
            "message": guard(prefix + tip),
            "suggestions": ["calm", "story", "talk"],
            "sources": [h["id"] for h in hits],
        }

    try:
        text = call_gemini(contents, system)
    except GeminiError as e:
        raise HTTPException(502, str(e))
    if detect_safety(text)["level"] == "urgent":  # second safety pass on the model output
        return {"mode": "safety", "safety": {"level": "concern"}, "message": SAFETY_MSG[lang]["concern"],
                "suggestions": ["help", "calm"], "sources": ["kb-trusted-adult"]}

    low = normalize(text)
    if any(w in low for w in ("breath", "تنفس")):
        first = "calm"
    elif any(w in low for w in ("story", "practi", "قصة", "نتدرب")):
        first = "story"
    else:
        first = "talk"
    suggestions = list(dict.fromkeys([first, "calm", "story", "talk"]))[:3]
    return {"mode": "ai", "safety": safety, "message": guard(text), "suggestions": suggestions,
            "sources": [h["id"] for h in hits]}


@app.post("/api/story")
def story(inp: StoryIn):
    lang_name = "Arabic" if inp.lang == "ar" else "English"
    system = (
        f"Write a social story for an autistic child in {lang_name}. Use 5 or 6 pages, each one short, literal, positive "
        "sentence, describing the situation, the feeling, a coping step and a polite phrase to use. "
        "No diagnosis or medical content. Return only JSON: {\"title\":str,\"pages\":[str],\"practice\":{\"q\":str,"
        "\"options\":[{\"text\":str,\"good\":bool,\"fb\":str}]}} with 3 options and at least one good option."
    )
    prompt = (f"Scenario: {SCENARIOS.get(inp.scenario, inp.scenario)}. Character name: {inp.name or 'Sam'}. "
              f"Feeling: {inp.feelingLabel or 'nervous'}. Preferred calming strategy: {inp.strategy}.")
    if not GEMINI_API_KEY:
        who = inp.name or ("Sam" if inp.lang != "ar" else "سامي")
        if inp.lang == "ar":
            return {
                "mode": "kb-fallback",
                "title": f"قصة {who}",
                "pages": [
                    f"يرى {who} موقفًا جديدًا اليوم.",
                    f"يشعر {who} ببعض التوتر في جسده.",
                    f"يتذكر {who} خطته الهادئة: {inp.strategy}.",
                    f"يتنفس {who} ببطء ويشعر بأمان أكبر.",
                ],
                "practice": {
                    "q": f"ماذا يمكن أن يفعل {who}؟",
                    "options": [
                        {"text": "أتنفس بهدوء وأطلب المساعدة بلطف", "good": True, "fb": "رائع! هذا يساعد كثيرًا."},
                        {"text": "أصرخ وأغادر فورًا", "good": False, "fb": "يمكننا أن نجرب خطة هادئة أولًا."},
                    ],
                },
            }
        return {
            "mode": "kb-fallback",
            "title": f"{who}'s calm story",
            "pages": [
                f"{who} notices a tricky moment today.",
                f"{who} feels big feelings inside.",
                f"{who} remembers a calm plan: {inp.strategy}.",
                f"{who} takes a slow breath and feels ready.",
            ],
            "practice": {
                "q": f"What can {who} try next?",
                "options": [
                    {"text": "Use my calm plan and ask kindly", "good": True, "fb": "Great choice!"},
                    {"text": "Keep it all inside", "good": False, "fb": "It helps to use a calm plan or ask."},
                ],
            },
        }

    try:
        raw = call_gemini([{"role": "user", "parts": [{"text": prompt}]}], system, max_tokens=2048, json_mode=True)
        data = json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
        pages = [guard(str(p), 30) for p in data["pages"]][:7]
        opts = data["practice"]["options"][:4]
        if len(pages) < 3 or not opts or not any(o.get("good") for o in opts):
            raise ValueError("incomplete story")
    except GeminiError as e:
        raise HTTPException(502, str(e))
    except (ValueError, KeyError, TypeError) as e:
        raise HTTPException(502, f"Gemini story was not usable: {e}")
    return {
        "mode": "ai",
        "title": guard(str(data.get("title", "")), 12),
        "pages": pages,
        "practice": {
            "q": guard(str(data["practice"]["q"]), 30),
            "options": [{"text": guard(str(o["text"]), 15), "good": bool(o.get("good")), "fb": guard(str(o.get("fb", "")), 30)} for o in opts],
        },
    }
