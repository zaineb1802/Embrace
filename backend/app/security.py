"""Password hashing, JWTs and role-based access dependencies.

Roles:
  caregiver / admin  - JWT from /v1/auth/login; may only access their own children.
  child              - device token issued by the caregiver for ONE child profile; may chat,
                       practise stories, check in and ask for help. Cannot read alerts, memory
                       or other children, and cannot change settings.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import Caregiver, ChildProfile

ALGO = "HS256"


def hash_password(password: str, iterations: Optional[int] = None) -> str:
    iterations = iterations or get_settings().password_iterations
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, it, salt_b64, hash_b64 = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(salt_b64), int(it))
        return hmac.compare_digest(dk, base64.b64decode(hash_b64))
    except (ValueError, TypeError):
        return False


def _encode(payload: dict, ttl: timedelta) -> str:
    now = datetime.now(timezone.utc)
    payload = {**payload, "iat": int(now.timestamp()), "exp": int((now + ttl).timestamp()), "iss": "embrace"}
    return jwt.encode(payload, get_settings().jwt_secret, algorithm=ALGO)


def caregiver_token(c: Caregiver) -> str:
    return _encode({"sub": c.id, "role": c.role, "tv": c.token_version}, timedelta(hours=get_settings().caregiver_token_hours))


def child_token(child: ChildProfile) -> str:
    return _encode({"sub": child.id, "role": "child", "cv": child.child_token_version, "cg": child.caregiver_id},
                   timedelta(days=get_settings().child_token_days))


@dataclass
class Principal:
    role: str  # caregiver | admin | child
    id: str
    caregiver: Optional[Caregiver] = None
    child: Optional[ChildProfile] = None


_unauth = HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})


def _decode(request: Request) -> dict:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise _unauth
    try:
        return jwt.decode(auth[7:].strip(), get_settings().jwt_secret, algorithms=[ALGO], issuer="embrace")
    except jwt.PyJWTError:
        raise _unauth


def get_principal(request: Request, db: Session = Depends(get_db)) -> Principal:
    claims = _decode(request)
    role = claims.get("role")
    if role in ("caregiver", "admin"):
        cg = db.get(Caregiver, claims.get("sub"))
        if cg is None or cg.token_version != claims.get("tv"):
            raise _unauth
        p = Principal(cg.role, cg.id, caregiver=cg)
    elif role == "child":
        child = db.get(ChildProfile, claims.get("sub"))
        if child is None or child.child_token_version != claims.get("cv"):
            raise _unauth
        p = Principal("child", child.id, child=child)
    else:
        raise _unauth
    request.state.principal_id = p.id
    return p


def require_caregiver(p: Principal = Depends(get_principal)) -> Caregiver:
    if p.role not in ("caregiver", "admin") or p.caregiver is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Caregiver access required")
    return p.caregiver


def require_admin(c: Caregiver = Depends(require_caregiver)) -> Caregiver:
    if c.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")
    return c


def require_child(p: Principal = Depends(get_principal)) -> ChildProfile:
    if p.role != "child" or p.child is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Child session required")
    return p.child


def owned_child(db: Session, caregiver: Caregiver, child_id: str) -> ChildProfile:
    child = db.get(ChildProfile, child_id)
    # Same 404 for "missing" and "not yours" so ids cannot be probed.
    if child is None or child.caregiver_id != caregiver.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Child profile not found")
    return child
