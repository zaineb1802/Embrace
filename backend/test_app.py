"""Backend smoke tests (no API key needed). Run: cd mvp/backend && python -m pytest -q  (or: python test_app.py)"""
from fastapi.testclient import TestClient
from app import app

c = TestClient(app)


def test_health():
    assert c.get("/api/health").json()["ok"] is True


def test_grounded_reply():
    r = c.post("/api/respond", json={"emotion": "overwhelmed", "chips": ["It is too loud"]}).json()
    assert r["safety"]["level"] == "none" and "kb-sensory-quiet" in r["sources"]


def test_bullying_escalates():
    r = c.post("/api/respond", json={"emotion": "sad", "text": "they laughed at me and pushed me"}).json()
    assert r["safety"]["level"] in ("concern", "urgent") and "trusted adult" in r["message"]


def test_arabic_urgent():
    r = c.post("/api/respond", json={"text": "ولد ضربني", "lang": "ar"}).json()
    assert r["safety"]["level"] == "urgent"


if __name__ == "__main__":
    for f in [test_health, test_grounded_reply, test_bullying_escalates, test_arabic_urgent]:
        f(); print("ok", f.__name__)
