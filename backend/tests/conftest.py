"""Test fixtures: isolated SQLite DB per test, fake LLM provider, no network."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.update({
    "APP_ENV": "test", "LOG_JSON": "false", "LOG_LEVEL": "WARNING", "PASSWORD_ITERATIONS": "1000",
    "JWT_SECRET": "test-secret-test-secret-test-secret-123", "GEMINI_API_KEY": "", "GROQ_API_KEY": "",
    "OPENROUTER_API_KEY": "", "OPENAI_COMPAT_API_KEY": "", "SMTP_HOST": "", "TWILIO_ACCOUNT_SID": "",
    "EMBEDDING_PROVIDER": "local", "ADMIN_EMAILS": "admin@example.com", "RATE_LIMIT_CHAT_PER_MIN": "1000",
    "RATE_LIMIT_AUTH_PER_MIN": "1000", "RATE_LIMIT_DEFAULT_PER_MIN": "1000",
})


class FakeProvider:
    """Scriptable provider: records prompts, returns canned JSON/text."""

    name = "fake"

    def __init__(self):
        self.calls = []
        self.safety_level = "none"
        self.safety_categories: list = []
        self.fail = False
        self.reply = "I hear you. Headphones can make sounds softer. Do you want to try them?"

    async def complete(self, system, messages, *, max_tokens=512, json_mode=False, timeout=25.0):
        from app.services.llm import LLMError

        self.calls.append({"system": system, "messages": [(m.role, m.content) for m in messages], "json": json_mode})
        if self.fail:
            raise LLMError("fake provider down")
        if "triage classifier" in system:
            return json.dumps({"level": self.safety_level, "categories": self.safety_categories, "reason": "test"})
        if "social story" in system:
            return json.dumps({"title": "Sam joins in", "pages": ["Sam sees a game.", "Sam feels nervous.", "Sam breathes slowly.",
                                                                  "Sam asks: can I play?", "Sam plays and smiles."],
                               "practice": {"q": "What can Sam say?", "options": [
                                   {"text": "Can I play too?", "good": True, "fb": "Great!"},
                                   {"text": "Grab the ball", "good": False, "fb": "Try asking."},
                                   {"text": "Wait and ask", "good": True, "fb": "Nice!"}]}})
        if "Summarise this conversation" in system:
            return json.dumps({"summary": "Child felt worried about noise; headphones helped.",
                               "memories": [{"kind": "strategy", "text": "Headphones help in noisy places"}]})
        return self.reply

    def generation_calls(self):
        return [c for c in self.calls if "Embrace Buddy" in c["system"]]


@pytest.fixture()
def settings_env(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    from app.config import get_settings
    from app.db import reset_engine
    from app.middleware import limiter
    from app.rag.embeddings import reset_embedder

    get_settings.cache_clear()
    reset_engine()
    reset_embedder()
    limiter.reset()
    yield get_settings()
    reset_engine()
    get_settings.cache_clear()


@pytest.fixture()
def db(settings_env):
    from app.db import Base, SessionLocal, get_engine
    from app.rag.store import seed_kb

    Base.metadata.create_all(get_engine())
    s = SessionLocal()
    seed_kb(s)
    yield s
    s.close()


@pytest.fixture()
def fake():
    return FakeProvider()


@pytest.fixture()
def client(db, fake):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from app.services.llm import LLMClient

    app = create_app(LLMClient([fake]))
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def offline_client(db):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from app.services.llm import LLMClient

    with TestClient(create_app(LLMClient([]))) as c:
        yield c


CHILD = {
    "nickname": "Sami", "age_band": "7-9", "language": "en", "communication_style": "short_literal",
    "sensory_preferences": ["sound_sensitive"], "known_triggers": ["sudden loud noises"],
    "calming_activities": ["headphones", "breathing"],
    "trusted_contacts": [{"name": "Mum", "relation": "parent", "phone": "+44 7700 900000", "notify": True}],
    "emergency_number": "999", "consent_profile": True, "consent_memory": True,
}


def register(c, email="carer@example.com", password="correct-horse-1"):
    r = c.post("/v1/auth/register", json={"email": email, "password": password, "display_name": "Carer"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def make_child(c, headers, **over):
    r = c.post("/v1/children", json={**CHILD, **over}, headers=headers)
    assert r.status_code == 201, r.text
    child = r.json()
    t = c.post(f"/v1/children/{child['id']}/child-token", headers=headers).json()["child_token"]
    return child, {"Authorization": f"Bearer {t}"}
