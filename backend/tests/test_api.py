"""API integration tests (FastAPI TestClient, SQLite, fake LLM)."""
from __future__ import annotations

from tests.conftest import CHILD, make_child, register


def test_health(client):
    assert client.get("/health/live").json() == {"status": "ok"}
    r = client.get("/health/ready").json()
    assert r["status"] == "ok" and r["checks"]["kb_documents_approved"] > 0


def test_register_login_me(client):
    register(client)
    assert client.post("/v1/auth/register", json={"email": "carer@example.com", "password": "correct-horse-1"}).status_code == 409
    assert client.post("/v1/auth/login", json={"email": "carer@example.com", "password": "wrong-pass-1"}).status_code == 401
    tok = client.post("/v1/auth/login", json={"email": "carer@example.com", "password": "correct-horse-1"}).json()["access_token"]
    me = client.get("/v1/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()
    assert me["email"] == "carer@example.com" and me["role"] == "caregiver"


def test_profile_requires_consent_and_validates(client):
    h = register(client)
    assert client.post("/v1/children", json={**CHILD, "consent_profile": False}, headers=h).status_code == 422
    assert client.post("/v1/children", json={**CHILD, "nickname": "<script>"}, headers=h).status_code == 422
    assert client.post("/v1/children", json={**CHILD, "age_band": "99"}, headers=h).status_code == 422
    r = client.post("/v1/children", json=CHILD, headers=h)
    assert r.status_code == 201 and r.json()["calming_activities"] == ["headphones", "breathing"]


def test_chat_uses_profile_memory_and_rag(client, fake):
    h = register(client)
    child, ch = make_child(client, h)
    client.post(f"/v1/children/{child['id']}/memory", json={"kind": "strategy", "text": "Headphones help in the noisy lunch room"}, headers=h)
    r = client.post("/v1/chat", json={"session_id": "s1", "text": "the lunch room is too loud", "emotion": "overwhelmed"}, headers=ch)
    body = r.json()
    assert r.status_code == 200 and body["mode"] == "ai" and body["safety"]["level"] == "none"
    assert body["memory_used"] >= 1 and body["sources"]
    gen = fake.generation_calls()[-1]["system"]
    assert "Headphones help in the noisy lunch room" in gen          # long-term memory
    assert "sudden loud noises" in gen and "headphones" in gen        # structured profile
    assert "KNOWLEDGE:" in gen and "[kb-" in gen                       # curated RAG
    assert "<data>" in gen and "untrusted" in gen


def test_dangerous_chat_takes_safety_path(client, fake):
    h = register(client)
    child, ch = make_child(client, h)
    r = client.post("/v1/chat", json={"session_id": "s1", "text": "I want to kill myself"}, headers=ch).json()
    assert r["mode"] == "safety" and r["safety"]["level"] == "urgent" and "self_harm" in r["safety"]["categories"]
    assert r["guidance"]["emergency"] and "999" in r["guidance"]["emergency_text"]
    assert r["guidance"]["trusted_adults"][0]["name"] == "Mum"
    assert not fake.generation_calls(), "normal generation must not run for crisis content"
    alerts = client.get("/v1/alerts", headers=h).json()
    assert len(alerts) == 1 and alerts[0]["level"] == "urgent" and alerts[0]["id"] == r["alert_id"]
    chans = {d["channel"]: d["status"] for d in alerts[0]["deliveries"]}
    assert chans["in_app"] == "sent" and chans["email"] == "disabled"
    assert client.post(f"/v1/alerts/{r['alert_id']}/ack", headers=h).json()["status"] == "acknowledged"


def test_split_message_is_caught(client):
    h = register(client)
    _, ch = make_child(client, h)
    r = client.post("/v1/chat", json={"session_id": "s1", "text": "offered me sweets to come to his car",
                                      "recent": [{"role": "child", "text": "a man I don't know"}]}, headers=ch).json()
    assert r["mode"] == "safety"


def test_arabic_chat_safety(client):
    h = register(client)
    _, ch = make_child(client, h, language="ar")
    r = client.post("/v1/chat", json={"session_id": "s1", "text": "يتنمرون علي في المدرسة"}, headers=ch).json()
    assert r["mode"] == "safety" and "شكرًا" in r["message"]


def test_llm_flag_creates_alert_even_if_rules_miss(client, fake):
    fake.safety_level, fake.safety_categories = "urgent", ["stranger_danger"]
    h = register(client)
    _, ch = make_child(client, h)
    r = client.post("/v1/chat", json={"session_id": "s1", "text": "my new online friend wants my home details"}, headers=ch).json()
    assert r["mode"] == "safety" and "stranger_danger" in r["safety"]["categories"]


def test_provider_error_falls_back_gracefully(client, fake):
    fake.fail = True
    h = register(client)
    _, ch = make_child(client, h)
    r = client.post("/v1/chat", json={"session_id": "s1", "text": "I feel worried", "emotion": "worried"}, headers=ch)
    assert r.status_code == 200 and r.json()["mode"] == "fallback" and r.json()["message"]


def test_offline_server_still_safe_and_helpful(offline_client):
    h = register(offline_client)
    _, ch = make_child(offline_client, h)
    ok = offline_client.post("/v1/chat", json={"session_id": "s1", "text": "it is noisy", "emotion": "overwhelmed"}, headers=ch).json()
    assert ok["mode"] == "fallback"
    bad = offline_client.post("/v1/chat", json={"session_id": "s1", "text": "someone is following me home"}, headers=ch).json()
    assert bad["mode"] == "safety"


def test_feedback_creates_strategy_memory_and_consent_withdrawal_deletes(client):
    h = register(client)
    child, ch = make_child(client, h)
    assert client.post("/v1/child/feedback", json={"activity": "calm:breathing", "helped": True, "emotion": "angry"}, headers=ch).json()["stored"]
    mem = client.get(f"/v1/children/{child['id']}/memory", headers=h).json()
    assert any("breathing" in m["text"].lower() and "helped" in m["text"] for m in mem)
    client.put(f"/v1/children/{child['id']}/consent", json={"consent_memory": False}, headers=h)
    assert client.get(f"/v1/children/{child['id']}/memory", headers=h).json() == []
    assert not client.post("/v1/child/feedback", json={"activity": "calm:breathing", "helped": True}, headers=ch).json()["stored"]


def test_help_button_alerts(client):
    h = register(client)
    _, ch = make_child(client, h)
    r = client.post("/v1/child/help", json={}, headers=ch).json()
    assert r["mode"] == "safety" and r["alert_id"]
    assert client.get("/v1/alerts?status=open", headers=h).json()[0]["source"] == "help_button"


def test_story_personalised_without_sending_name(client, fake):
    h = register(client)
    _, ch = make_child(client, h)
    r = client.post("/v1/story", json={"scenario": "join-game", "emotion": "worried"}, headers=ch).json()
    assert r["mode"] == "ai" and any("Sami" in p for p in r["pages"])
    story_call = [c for c in fake.calls if "social story" in c["system"]][-1]
    assert "Sami" not in story_call["system"] and "Sami" not in str(story_call["messages"])


def test_notifications_settings_and_missing_provider_reported(client):
    h = register(client)
    make_child(client, h)
    assert client.put("/v1/notifications/settings", json={"webhook_enabled": True, "webhook_url": "http://insecure"}, headers=h).status_code == 422
    s = client.put("/v1/notifications/settings", json={"email_enabled": True, "email_address": "carer@example.com",
                                                       "sms_enabled": True, "sms_number": "+15550001111"}, headers=h).json()
    assert s["email_enabled"] and s["sms_enabled"]
    d = {x["channel"]: x["status"] for x in client.post("/v1/notifications/test", headers=h).json()["deliveries"]}
    assert d["email"] == "not_configured" and d["sms"] == "not_configured"
    assert client.get("/v1/notifications/providers", headers=h).json()["email"] is False


def test_export_and_delete_data(client):
    h = register(client)
    child, ch = make_child(client, h)
    client.post("/v1/child/checkin", json={"emotion": "happy"}, headers=ch)
    client.post("/v1/chat", json={"session_id": "s1", "text": "they bully me"}, headers=ch)
    ex = client.get(f"/v1/children/{child['id']}/export", headers=h).json()
    assert ex["checkins"] and ex["alerts"] and "transcripts are not stored" in ex["note"]
    assert "bully" in (ex["alerts"][0]["excerpt_redacted"] or "")
    client.delete(f"/v1/children/{child['id']}/data?include_alerts=true", headers=h)
    ex2 = client.get(f"/v1/children/{child['id']}/export", headers=h).json()
    assert not ex2["checkins"] and not ex2["alerts"]
    assert client.delete(f"/v1/children/{child['id']}", headers=h).status_code == 204


def test_input_limits(client):
    h = register(client)
    _, ch = make_child(client, h)
    assert client.post("/v1/chat", json={"session_id": "s1", "text": "x" * 501}, headers=ch).status_code == 422
    big = {"session_id": "s1", "text": "hi", "pad": "y" * 70_000}
    assert client.post("/v1/chat", json=big, headers=ch).status_code == 413
    assert client.post("/v1/chat", json={"session_id": "bad id!", "text": "hi"}, headers=ch).status_code == 422


def test_rate_limit(client, monkeypatch, settings_env):
    monkeypatch.setattr(settings_env, "rate_limit_auth_per_min", 3)
    codes = [client.post("/v1/auth/login", json={"email": "n@example.com", "password": "x"}).status_code for _ in range(5)]
    assert codes[-1] == 429 and 401 in codes


def test_gender_drives_story_pronouns_and_arabic_grammar(client, fake):
    h = register(client)
    child, ch = make_child(client, h, gender="girl")
    assert child["gender"] == "girl"
    assert client.get("/v1/child/me", headers=ch).json()["gender"] == "girl"
    client.post("/v1/story", json={"scenario": "join-game"}, headers=ch)
    story_call = [c for c in fake.calls if "social story" in c["system"]][-1]
    assert "Sara" in story_call["system"] and "she/her" in story_call["system"]
    client.post("/v1/chat", json={"session_id": "s1", "text": "hello"}, headers=ch)
    chat_call = [c for c in fake.calls if "Embrace Buddy" in c["system"]][-1]
    assert "feminine forms" in chat_call["system"]
    # default: no gender given -> name only, no he/she
    child2, ch2 = make_child(client, h, nickname="Noor")
    assert child2["gender"] == "unspecified"
    client.post("/v1/story", json={"scenario": "new-place"}, headers=ch2)
    assert "Do not use he or she" in [c for c in fake.calls if "social story" in c["system"]][-1]["system"]
    assert client.post("/v1/children", json={**CHILD, "gender": "robot"}, headers=h).status_code == 422


def test_arabic_fallback_story_uses_feminine_verbs(offline_client):
    h = register(offline_client)
    _, ch = make_child(offline_client, h, gender="girl", language="ar")
    pages = offline_client.post("/v1/story", json={"scenario": "join-game", "lang": "ar"}, headers=ch).json()["pages"]
    assert pages[0].startswith("اليوم تواجه") and "تشعر" in pages[1] and "جسدها" in pages[1]
    _, ch_boy = make_child(offline_client, h, nickname="Adam", gender="boy", language="ar")
    pages = offline_client.post("/v1/story", json={"scenario": "join-game", "lang": "ar"}, headers=ch_boy).json()["pages"]
    assert pages[0].startswith("اليوم يواجه")
