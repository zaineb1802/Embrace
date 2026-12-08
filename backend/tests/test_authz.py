"""Caregiver / child role-based access tests."""
from __future__ import annotations

import jwt

from tests.conftest import make_child, register


def test_caregiver_cannot_access_other_caregivers_child(client):
    a = register(client, "a@example.com")
    b = register(client, "b@example.com")
    child, _ = make_child(client, a)
    cid = child["id"]
    for method, path in [("get", f"/v1/children/{cid}"), ("get", f"/v1/children/{cid}/memory"),
                         ("get", f"/v1/children/{cid}/export"), ("post", f"/v1/children/{cid}/child-token"),
                         ("delete", f"/v1/children/{cid}")]:
        assert getattr(client, method)(path, headers=b).status_code == 404, path
    assert client.get("/v1/children", headers=b).json() == []


def test_caregiver_cannot_see_or_ack_other_alerts(client):
    a = register(client, "a@example.com")
    b = register(client, "b@example.com")
    _, ch = make_child(client, a)
    alert_id = client.post("/v1/chat", json={"session_id": "s1", "text": "I want to kill myself"}, headers=ch).json()["alert_id"]
    assert client.get("/v1/alerts", headers=b).json() == []
    assert client.post(f"/v1/alerts/{alert_id}/ack", headers=b).status_code == 404


def test_child_token_cannot_use_caregiver_endpoints(client):
    a = register(client)
    child, ch = make_child(client, a)
    for method, path in [("get", "/v1/children"), ("get", "/v1/alerts"), ("get", f"/v1/children/{child['id']}/memory"),
                         ("get", "/v1/notifications/settings"), ("get", "/v1/kb")]:
        assert getattr(client, method)(path, headers=ch).status_code == 403, path


def test_caregiver_token_cannot_chat_as_child(client):
    a = register(client)
    assert client.post("/v1/chat", json={"session_id": "s1", "text": "hi"}, headers=a).status_code == 403


def test_child_view_hides_caregiver_only_fields(client):
    a = register(client)
    _, ch = make_child(client, a)
    me = client.get("/v1/child/me", headers=ch).json()
    assert me["nickname"] == "Sami" and "known_triggers" not in me and "consent_memory" not in me


def test_revoked_child_token_rejected(client):
    a = register(client)
    child, ch = make_child(client, a)
    assert client.post(f"/v1/children/{child['id']}/child-token/revoke", headers=a).status_code == 204
    assert client.get("/v1/child/me", headers=ch).status_code == 401


def test_logout_all_invalidates_caregiver_tokens(client):
    a = register(client)
    client.post("/v1/auth/logout-all", headers=a)
    assert client.get("/v1/auth/me", headers=a).status_code == 401


def test_missing_and_forged_tokens(client):
    assert client.get("/v1/children").status_code == 401
    forged = jwt.encode({"sub": "x", "role": "admin", "tv": 1, "iss": "embrace"}, "wrong-secret", algorithm="HS256")
    assert client.get("/v1/children", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_only_admin_reviews_kb(client):
    a = register(client)
    assert client.post("/v1/kb/kb-breathing/review", json={"lang": "en", "status": "retired"}, headers=a).status_code == 403
    admin = register(client, "admin@example.com")
    r = client.post("/v1/kb/kb-breathing/review", json={"lang": "en", "status": "retired"}, headers=admin)
    assert r.status_code == 200 and r.json()["reviewed_by"] == "admin@example.com"
