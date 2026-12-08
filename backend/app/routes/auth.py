from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..models import Caregiver, NotificationSettings
from ..schemas import CaregiverOut, LoginIn, RegisterIn, TokenOut
from ..security import caregiver_token, hash_password, require_caregiver, verify_password
from ..services.alerts import audit

router = APIRouter(prefix="/v1/auth", tags=["auth"])
_DUMMY_HASH = None


@router.post("/register", response_model=TokenOut, status_code=201)
def register(inp: RegisterIn, db: Session = Depends(get_db)):
    email = inp.email.lower()
    if db.scalars(select(Caregiver).where(Caregiver.email == email)).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    role = "admin" if email in get_settings().admin_email_set else "caregiver"
    cg = Caregiver(email=email, password_hash=hash_password(inp.password), display_name=inp.display_name, role=role)
    db.add(cg)
    db.commit()
    db.add(NotificationSettings(caregiver_id=cg.id, email_address=email))
    db.commit()
    audit(db, "caregiver", cg.id, "register")
    return TokenOut(access_token=caregiver_token(cg), role=cg.role)


@router.post("/login", response_model=TokenOut)
def login(inp: LoginIn, db: Session = Depends(get_db)):
    global _DUMMY_HASH
    cg = db.scalars(select(Caregiver).where(Caregiver.email == inp.email.lower())).first()
    if cg is None:
        _DUMMY_HASH = _DUMMY_HASH or hash_password("timing-equaliser")
        verify_password(inp.password, _DUMMY_HASH)  # similar timing for unknown emails
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    if not verify_password(inp.password, cg.password_hash):
        audit(db, "caregiver", cg.id, "login_failed")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    audit(db, "caregiver", cg.id, "login")
    return TokenOut(access_token=caregiver_token(cg), role=cg.role)


@router.get("/me", response_model=CaregiverOut)
def me(cg: Caregiver = Depends(require_caregiver)):
    return cg


@router.post("/logout-all", status_code=204)
def logout_all(cg: Caregiver = Depends(require_caregiver), db: Session = Depends(get_db)):
    cg.token_version += 1
    db.commit()
    audit(db, "caregiver", cg.id, "logout_all")
