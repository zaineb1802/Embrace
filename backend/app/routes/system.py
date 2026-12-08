"""Health checks and knowledge-base review."""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..models import Caregiver, KbDocument
from ..rag.store import review_document
from ..schemas import KbDocOut, KbReviewIn
from ..security import require_admin, require_caregiver
from ..services.alerts import audit

router = APIRouter(tags=["system"])


@router.get("/health/live")
def live():
    return {"status": "ok"}


@router.get("/health/ready")
def ready(request: Request, db: Session = Depends(get_db)):
    s = get_settings()
    checks = {}
    try:
        db.execute(text("SELECT 1"))
        checks["database"] = "ok"
        n = db.scalar(select(func.count()).select_from(KbDocument).where(KbDocument.status == "approved")) or 0
        checks["kb_documents_approved"] = n
    except Exception as e:  # pragma: no cover
        checks["database"] = f"error: {type(e).__name__}"
    llm = request.app.state.llm
    checks["llm_providers"] = llm.names or "none (fallback replies only)"
    checks["safety_llm_check"] = bool(s.safety_llm_check and llm.available)
    checks["email_provider"] = s.smtp_configured
    checks["sms_provider"] = s.twilio_configured
    checks["embedding"] = s.embedding_provider
    ok = checks["database"] == "ok" and checks.get("kb_documents_approved", 0) > 0
    return JSONResponse({"status": "ok" if ok else "degraded", "checks": checks}, status_code=200 if ok else 503)


@router.get("/v1/kb", response_model=List[KbDocOut])
def list_kb(lang: Optional[str] = Query(None, pattern="^(en|ar)$"), cg: Caregiver = Depends(require_caregiver),
            db: Session = Depends(get_db)):
    q = select(KbDocument)
    if lang:
        q = q.where(KbDocument.lang == lang)
    return db.scalars(q.order_by(KbDocument.id, KbDocument.lang)).all()


@router.post("/v1/kb/{doc_id}/review", response_model=KbDocOut)
def review_kb(doc_id: str, inp: KbReviewIn, admin: Caregiver = Depends(require_admin), db: Session = Depends(get_db)):
    try:
        row = review_document(db, doc_id, inp.lang, inp.status, admin.email)
    except KeyError:
        raise HTTPException(404, "Document not found")
    audit(db, "caregiver", admin.id, "kb_reviewed", "kb_document", f"{doc_id}:{inp.lang}", {"status": inp.status})
    return row
