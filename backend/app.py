"""Embrace optional backend (FastAPI).

The MVP demo runs fully offline in the browser. This backend shows the planned
server-side pipeline:  safety layer -> retrieval over the curated KB -> LLM
generation constrained by a child-safe system prompt -> output guard.

Run:  uvicorn app:app --reload --port 8000   (from mvp/backend)
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

SHARED = Path(__file__).resolve().parent.parent / "shared"
KB = json.loads((SHARED / "knowledge-base.json").read_text(encoding="utf-8"))
LEX = json.loads((SHARED / "safety-lexicon.json").read_text(encoding="utf-8"))

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash").strip()
ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://localhost:4173").split(",") if o.strip()]

app = FastAPI(title="Embrace API (demo)", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["POST", "GET"], allow_headers=["Content-Type"])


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


def retrieve(emotion: Optional[str], text: str, k: int = 2) -> list:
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
- First validate the feeling. Then offer ONE concrete coping idea taken ONLY from the CONTEXT tips.
- End with one simple question or choice.
- Never diagnose, never give medical or therapy advice, never claim to replace parents, teachers or professionals.
- If the child mentions being hurt, bullied, unsafe or very upset, tell them to talk to a trusted adult now.
- Do not ask for names, addresses, school names or any personal details.
CONTEXT tips:
{context}"""


def call_gemini(prompt: str, system: str) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 300},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": GEMINI_API_KEY},
    )
    with urllib.request.urlopen(req, timeout=12) as r:
        data = json.loads(r.read())
    return data["candidates"][0]["content"]["parts"][0]["text"].strip()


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


# ---------- API ----------
class RespondIn(BaseModel):
    emotion: Optional[str] = None
    text: str = Field("", max_length=500)
    chips: List[str] = []
    lang: str = "en"


class StoryIn(BaseModel):
    scenario: str = "join-game"
    name: Optional[str] = Field(None, max_length=20)
    feelingLabel: Optional[str] = None
    strategy: str = "breathing"
    lang: str = "en"


@app.get("/api/health")
def health():
    return {"ok": True, "llm": bool(GEMINI_API_KEY), "model": GEMINI_MODEL if GEMINI_API_KEY else None}


@app.post("/api/respond")
def respond(inp: RespondIn):
    lang = "ar" if inp.lang == "ar" else "en"
    full = " ".join([inp.text, *inp.chips])
    safety = detect_safety(full)
    hits = retrieve(inp.emotion, full)
    sources = [h["id"] for h in hits]
    if safety["level"] != "none":  # safety always wins, no LLM call
        return {"mode": "server-safety", "safety": safety, "message": SAFETY_MSG[lang][safety["level"]],
                "adultCard": None, "suggestions": ["help", "calm"], "sources": ["kb-trusted-adult"]}

    tips = "\n".join(f"- [{h['id']}] {h['tip'][lang]}" for h in hits) or "- Every feeling is allowed."
    if GEMINI_API_KEY:
        try:
            system = SYSTEM_PROMPT.format(lang_name="Arabic" if lang == "ar" else "English", context=tips)
            prompt = f"Feeling selected: {inp.emotion or 'not chosen'}. Child said: {full or '(nothing)'}"
            text = call_gemini(prompt, system)
            # second safety pass on the model output
            if detect_safety(text)["level"] == "urgent":
                raise ValueError("unsafe model output")
            return {"mode": "server-llm", "safety": safety, "message": guard(text),
                    "suggestions": ["calm", "story", "talk"], "sources": sources}
        except Exception:
            pass  # fall through to grounded template
    msg = hits[0]["tip"][lang] if hits else ("Thank you for telling me." if lang == "en" else "شكرًا لأنك أخبرتني.")
    return {"mode": "server-template", "safety": safety, "message": guard(msg),
            "suggestions": ["calm", "story", "talk"], "sources": sources}


@app.post("/api/story")
def story(inp: StoryIn):
    if not GEMINI_API_KEY:
        raise HTTPException(503, "No LLM configured; client uses on-device story generator.")
    lang_name = "Arabic" if inp.lang == "ar" else "English"
    system = (
        f"Write a social story for an autistic child in {lang_name}. Use 5 short, literal, positive sentences, "
        "first or third person, describing the situation, feelings, a coping step and a polite phrase to use. "
        "No diagnosis or medical content. Return JSON: {\"title\":str,\"pages\":[str],\"practice\":{\"q\":str,"
        "\"options\":[{\"text\":str,\"good\":bool,\"fb\":str}]}}"
    )
    prompt = (f"Scenario: {inp.scenario}. Character name: {inp.name or 'Sam'}. Feeling: {inp.feelingLabel or 'nervous'}. "
              f"Preferred calming strategy: {inp.strategy}.")
    try:
        raw = call_gemini(prompt, system)
        data = json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
        data["pages"] = [guard(p, 30) for p in data["pages"]][:7]
        data["mode"] = "server-llm"
        return data
    except Exception as exc:  # client falls back to on-device generator
        raise HTTPException(502, f"LLM story generation failed: {type(exc).__name__}")
