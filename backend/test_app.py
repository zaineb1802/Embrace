"""Backend tests. Gemini is replaced by a fake, so no key or network is needed.
Run: cd mvp/backend && python -m pytest -q   (or: python test_app.py)"""
import json
import os

os.environ.setdefault("GEMINI_API_KEY", "test-key-not-real")

from fastapi.testclient import TestClient  # noqa: E402
import app as embrace  # noqa: E402

c = TestClient(embrace.app)
calls = []


def fake_gemini(contents, system, max_tokens=1024, json_mode=False, thinking=None):
    calls.append({"contents": contents, "system": system})
    if json_mode:
        return json.dumps({"title": "Joining a game", "pages": ["Sam sees a game.", "Sam feels nervous.", "Sam breathes slowly.", "Sam asks: Can I play too?", "They say yes."],
                           "practice": {"q": "What can Sam say?", "options": [{"text": "Can I play too?", "good": True, "fb": "Yes!"}, {"text": "Grab the ball", "good": False, "fb": "Ask first."}, {"text": "Say nothing", "good": False, "fb": "You can ask."}]}})
    return "I hear you. Would you like to breathe with me?"


embrace.call_gemini = fake_gemini


def test_health():
    assert c.get("/api/health").json()["ok"] is True


def test_ai_reply_uses_kb_context():
    calls.clear()
    r = c.post("/api/respond", json={"emotion": "overwhelmed", "chips": ["It is too loud"]}).json()
    assert r["mode"] == "ai" and "kb-sensory-quiet" in r["sources"]
    assert "kb-sensory-quiet" in calls[0]["system"]
    assert r["suggestions"][0] == "calm"


def test_history_is_sent_as_alternating_turns():
    calls.clear()
    hist = [{"role": "child", "text": "Sad"}, {"role": "buddy", "text": "You feel sad."}, {"role": "child", "text": "I lost my toy"}, {"role": "buddy", "text": "Where did you see it last?"}]
    c.post("/api/respond", json={"emotion": "sad", "text": "yes", "history": hist})
    roles = [m["role"] for m in calls[0]["contents"]]
    assert roles == ["user", "model", "user", "model", "user"] and calls[0]["contents"][-1]["parts"][0]["text"] == "yes"


def test_bullying_escalates_without_llm():
    calls.clear()
    r = c.post("/api/respond", json={"emotion": "sad", "text": "they laughed at me and pushed me"}).json()
    assert r["safety"]["level"] in ("concern", "urgent") and "trusted adult" in r["message"] and not calls


def test_arabic_urgent():
    r = c.post("/api/respond", json={"text": "ولد ضربني", "lang": "ar"}).json()
    assert r["safety"]["level"] == "urgent"


def test_gemini_failure_is_a_clear_error():
    def broken(*a, **k):
        raise embrace.GeminiError("Gemini returned HTTP 400: API key not valid")
    embrace.call_gemini = broken
    try:
        r = c.post("/api/respond", json={"emotion": "happy", "text": "hi"})
        assert r.status_code == 502 and "API key" in r.json()["detail"]
    finally:
        embrace.call_gemini = fake_gemini


def test_story_from_gemini():
    r = c.post("/api/story", json={"scenario": "join-game", "name": "Lina"}).json()
    assert r["mode"] == "ai" and len(r["pages"]) >= 3 and any(o["good"] for o in r["practice"]["options"])


if __name__ == "__main__":
    for f in [test_health, test_ai_reply_uses_kb_context, test_history_is_sent_as_alternating_turns, test_bullying_escalates_without_llm, test_arabic_urgent, test_gemini_failure_is_a_clear_error, test_story_from_gemini]:
        f(); print("ok", f.__name__)
