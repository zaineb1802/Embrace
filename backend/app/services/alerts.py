"""Caregiver alert creation + privacy-conscious audit trail."""
from __future__ import annotations

import hashlib
import logging
from typing import Optional

from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import AuditLog, ChildProfile, NotificationSettings, SafetyAlert
from ..notifications.service import deliver
from ..safety.pipeline import SafetyAssessment
from ..text import redact

log = logging.getLogger("embrace.alerts")


def audit(db: Session, actor_type: str, actor_id: str, action: str, target_type: str = "", target_id: str = "",
          meta: Optional[dict] = None) -> None:
    db.add(AuditLog(actor_type=actor_type, actor_id=actor_id, action=action, target_type=target_type,
                    target_id=target_id, meta=meta or {}))
    db.commit()


def _detector_summary(a: SafetyAssessment) -> dict:
    d = a.detectors
    rules = d.get("rules", {})
    clf = d.get("classifier", {})
    llm = d.get("llm", {})
    return {
        "rules": {"level": rules.get("level"), "rule_ids": rules.get("rule_ids", []), "context_downgrade": rules.get("downgraded_for_context")},
        "classifier": {"level": clf.get("level"), "category": clf.get("category"), "score": clf.get("score")},
        "llm": {"available": llm.get("available"), "level": llm.get("level"), "categories": llm.get("categories"), "provider": llm.get("provider")},
        "disagreement": a.disagreement,
    }


async def create_alert(db: Session, child: ChildProfile, assessment: SafetyAssessment, text: str, source: str) -> SafetyAlert:
    s = get_settings()
    alert = SafetyAlert(
        child_id=child.id,
        caregiver_id=child.caregiver_id,
        level=assessment.level,
        categories=assessment.categories,
        detectors=_detector_summary(assessment),
        excerpt_redacted=redact(text, 160) if (s.safety_store_excerpt and text) else None,
        text_sha256=hashlib.sha256(text.encode()).hexdigest() if text else None,
        source=source,
    )
    db.add(alert)
    db.commit()
    prefs = db.get(NotificationSettings, child.caregiver_id)
    alert.deliveries = await deliver(alert, child, prefs)
    db.commit()
    audit(db, "system", "safety", "alert_created", "safety_alert", alert.id,
          {"level": alert.level, "categories": alert.categories, "deliveries": [(d["channel"], d["status"]) for d in alert.deliveries]})
    log.warning("safety alert", extra={"alert_id": alert.id, "level": alert.level, "categories": alert.categories})
    return alert
