"""Caregiver-only endpoints: child profiles, consent, contacts, memory review, alerts, notifications."""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..memory import service as memory
from ..models import (Caregiver, ChildProfile, ConversationSummary, EmotionCheckin, MemoryItem, NotificationSettings,
                      SafetyAlert, utcnow)
from ..notifications.service import deliver
from ..schemas import (AlertOut, ChildProfileIn, ChildProfileOut, ChildTokenOut, ConsentIn, ContactsIn, MemoryItemIn,
                       MemoryItemOut, NotificationSettingsIO, ProviderStatus)
from ..security import child_token, owned_child, require_caregiver
from ..services.alerts import audit

router = APIRouter(prefix="/v1", tags=["caregiver"])


# ---------------- child profiles ----------------
@router.get("/children", response_model=List[ChildProfileOut])
def list_children(cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    return db.scalars(select(ChildProfile).where(ChildProfile.caregiver_id == cg.id).order_by(ChildProfile.created_at)).all()


@router.post("/children", response_model=ChildProfileOut, status_code=201)
def create_child(inp: ChildProfileIn, cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    if len(cg.children) >= 10:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Maximum of 10 child profiles per caregiver")
    data = inp.model_dump()
    data["trusted_contacts"] = [c for c in data["trusted_contacts"]]
    child = ChildProfile(caregiver_id=cg.id, consent_updated_at=utcnow(), **data)
    db.add(child)
    db.commit()
    audit(db, "caregiver", cg.id, "child_created", "child", child.id, {"consent_memory": child.consent_memory})
    return child


@router.get("/children/{child_id}", response_model=ChildProfileOut)
def get_child(child_id: str, cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    return owned_child(db, cg, child_id)


@router.put("/children/{child_id}", response_model=ChildProfileOut)
def update_child(child_id: str, inp: ChildProfileIn, cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    child = owned_child(db, cg, child_id)
    data = inp.model_dump()
    consent_changed = data["consent_memory"] != child.consent_memory
    for k, v in data.items():
        setattr(child, k, v)
    if consent_changed:
        child.consent_updated_at = utcnow()
        if not child.consent_memory:  # withdrawing consent deletes stored memory
            memory.delete_memory(db, child.id)
            db.execute(delete(EmotionCheckin).where(EmotionCheckin.child_id == child.id))
    db.commit()
    audit(db, "caregiver", cg.id, "child_updated", "child", child.id, {"consent_changed": consent_changed})
    return child


@router.delete("/children/{child_id}", status_code=204)
def delete_child(child_id: str, cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    child = owned_child(db, cg, child_id)
    db.delete(child)
    db.commit()
    audit(db, "caregiver", cg.id, "child_deleted", "child", child_id)


@router.put("/children/{child_id}/contacts", response_model=ChildProfileOut)
def update_contacts(child_id: str, inp: ContactsIn, cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    child = owned_child(db, cg, child_id)
    child.trusted_contacts = [c.model_dump() for c in inp.trusted_contacts]
    db.commit()
    audit(db, "caregiver", cg.id, "contacts_updated", "child", child.id, {"count": len(child.trusted_contacts)})
    return child


@router.put("/children/{child_id}/consent", response_model=ChildProfileOut)
def update_consent(child_id: str, inp: ConsentIn, cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    child = owned_child(db, cg, child_id)
    child.consent_memory = inp.consent_memory
    child.consent_updated_at = utcnow()
    if not inp.consent_memory:
        memory.delete_memory(db, child.id)
        db.execute(delete(EmotionCheckin).where(EmotionCheckin.child_id == child.id))
    db.commit()
    audit(db, "caregiver", cg.id, "consent_updated", "child", child.id, {"consent_memory": inp.consent_memory})
    return child


@router.post("/children/{child_id}/child-token", response_model=ChildTokenOut)
def issue_child_token(child_id: str, cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    child = owned_child(db, cg, child_id)
    audit(db, "caregiver", cg.id, "child_token_issued", "child", child.id)
    return ChildTokenOut(child_token=child_token(child), child_id=child.id, expires_in_days=get_settings().child_token_days)


@router.post("/children/{child_id}/child-token/revoke", status_code=204)
def revoke_child_tokens(child_id: str, cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    child = owned_child(db, cg, child_id)
    child.child_token_version += 1
    db.commit()
    audit(db, "caregiver", cg.id, "child_tokens_revoked", "child", child.id)


# ---------------- data review ----------------
@router.get("/children/{child_id}/memory", response_model=List[MemoryItemOut])
def list_memory(child_id: str, cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    owned_child(db, cg, child_id)
    return db.scalars(select(MemoryItem).where(MemoryItem.child_id == child_id).order_by(MemoryItem.created_at.desc())).all()


@router.post("/children/{child_id}/memory", response_model=MemoryItemOut, status_code=201)
def add_memory(child_id: str, inp: MemoryItemIn, cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    child = owned_child(db, cg, child_id)
    if not child.consent_memory:
        raise HTTPException(status.HTTP_409_CONFLICT, "Memory consent is off for this child")
    item = memory.add_memory(db, child, inp.kind, inp.text, "caregiver")
    if item is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Memory text was empty after redaction")
    audit(db, "caregiver", cg.id, "memory_added", "child", child.id)
    return item


@router.delete("/children/{child_id}/memory/{item_id}", status_code=204)
def delete_memory_item(child_id: str, item_id: str, cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    owned_child(db, cg, child_id)
    if memory.delete_memory(db, child_id, item_id) == 0:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Memory item not found")
    audit(db, "caregiver", cg.id, "memory_deleted", "child", child_id)


@router.delete("/children/{child_id}/data", status_code=200)
def delete_child_data(child_id: str, include_alerts: bool = False, cg: Caregiver = Depends(require_caregiver),
                      db: Session = Depends(get_db)):
    """Delete stored memory, summaries and check-ins (and optionally alert history); keeps the profile."""
    owned_child(db, cg, child_id)
    n = memory.delete_memory(db, child_id)
    n += db.execute(delete(EmotionCheckin).where(EmotionCheckin.child_id == child_id)).rowcount or 0
    if include_alerts:
        n += db.execute(delete(SafetyAlert).where(SafetyAlert.child_id == child_id)).rowcount or 0
    db.commit()
    audit(db, "caregiver", cg.id, "child_data_deleted", "child", child_id, {"rows": n, "include_alerts": include_alerts})
    return {"deleted_rows": n}


@router.get("/children/{child_id}/export")
def export_child(child_id: str, cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    child = owned_child(db, cg, child_id)
    audit(db, "caregiver", cg.id, "child_exported", "child", child.id)
    return {
        "profile": ChildProfileOut.model_validate(child).model_dump(mode="json"),
        "memory": [MemoryItemOut.model_validate(m).model_dump(mode="json") for m in
                   db.scalars(select(MemoryItem).where(MemoryItem.child_id == child.id))],
        "summaries": [{"session_id": s.session_id, "summary": s.summary, "updated_at": s.updated_at.isoformat()} for s in
                      db.scalars(select(ConversationSummary).where(ConversationSummary.child_id == child.id))],
        "checkins": [{"emotion": c.emotion, "at": c.created_at.isoformat()} for c in
                     db.scalars(select(EmotionCheckin).where(EmotionCheckin.child_id == child.id))],
        "alerts": [AlertOut.model_validate(a).model_dump(mode="json") for a in
                   db.scalars(select(SafetyAlert).where(SafetyAlert.child_id == child.id))],
        "note": "Raw chat transcripts are not stored by Embrace.",
    }


@router.get("/children/{child_id}/checkins")
def list_checkins(child_id: str, limit: int = Query(30, ge=1, le=200), cg: Caregiver = Depends(require_caregiver),
                  db: Session = Depends(get_db)):
    owned_child(db, cg, child_id)
    rows = db.scalars(select(EmotionCheckin).where(EmotionCheckin.child_id == child_id)
                      .order_by(EmotionCheckin.created_at.desc()).limit(limit)).all()
    return [{"emotion": r.emotion, "at": r.created_at.isoformat()} for r in rows]


# ---------------- alerts ----------------
@router.get("/alerts", response_model=List[AlertOut])
def list_alerts(status_: Optional[str] = Query(None, alias="status", pattern="^(open|acknowledged)$"),
                limit: int = Query(50, ge=1, le=200), cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    q = select(SafetyAlert).where(SafetyAlert.caregiver_id == cg.id)
    if status_:
        q = q.where(SafetyAlert.status == status_)
    rows = db.scalars(q.order_by(SafetyAlert.created_at.desc()).limit(limit)).all()
    names = {c.id: c.nickname for c in cg.children}
    out = []
    for a in rows:
        o = AlertOut.model_validate(a)
        o.child_nickname = names.get(a.child_id)
        out.append(o)
    return out


@router.post("/alerts/{alert_id}/ack", response_model=AlertOut)
def ack_alert(alert_id: str, cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    a = db.get(SafetyAlert, alert_id)
    if a is None or a.caregiver_id != cg.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alert not found")
    a.status, a.acknowledged_at = "acknowledged", utcnow()
    db.commit()
    audit(db, "caregiver", cg.id, "alert_acknowledged", "safety_alert", a.id)
    return a


# ---------------- notification settings ----------------
def _prefs(db: Session, cg: Caregiver) -> NotificationSettings:
    p = db.get(NotificationSettings, cg.id)
    if p is None:
        p = NotificationSettings(caregiver_id=cg.id, email_address=cg.email)
        db.add(p)
        db.commit()
    return p


@router.get("/notifications/settings", response_model=NotificationSettingsIO)
def get_notifications(cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    return _prefs(db, cg)


@router.put("/notifications/settings", response_model=NotificationSettingsIO)
def put_notifications(inp: NotificationSettingsIO, cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    p = _prefs(db, cg)
    for k, v in inp.model_dump().items():
        setattr(p, k, v)
    db.commit()
    audit(db, "caregiver", cg.id, "notifications_updated")
    return p


@router.get("/notifications/providers", response_model=ProviderStatus)
def provider_status(cg: Caregiver = Depends(require_caregiver)):
    s = get_settings()
    return ProviderStatus(email=s.smtp_configured, sms=s.twilio_configured)


@router.post("/notifications/test")
async def test_notification(cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    """Sends a clearly-labelled test through every enabled channel and reports per-channel status."""
    children = cg.children
    if not children:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Create a child profile first")
    fake = SafetyAlert(id="test", child_id=children[0].id, caregiver_id=cg.id, level="urgent", categories=["test"],
                       created_at=utcnow())
    return {"deliveries": await deliver(fake, children[0], _prefs(db, cg))}
