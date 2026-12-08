"""Seed curated knowledge (idempotent) and, optionally, a demo caregiver + child.

  python -m scripts.seed                 # KB only
  python -m scripts.seed --demo          # also demo caregiver (credentials from DEMO_CAREGIVER_EMAIL / DEMO_CAREGIVER_PASSWORD)

Run migrations first:  alembic upgrade head
"""
from __future__ import annotations

import argparse
import os
import sys

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Caregiver, ChildProfile, NotificationSettings, utcnow
from app.rag.store import seed_kb
from app.security import hash_password


def seed_demo(db) -> str:
    email = os.getenv("DEMO_CAREGIVER_EMAIL", "demo.caregiver@example.com").lower()
    password = os.getenv("DEMO_CAREGIVER_PASSWORD", "")
    if len(password) < 10:
        sys.exit("Set DEMO_CAREGIVER_PASSWORD (10+ characters) in .env to create the demo caregiver.")
    cg = db.scalars(select(Caregiver).where(Caregiver.email == email)).first()
    if cg is None:
        cg = Caregiver(email=email, password_hash=hash_password(password), display_name="Demo caregiver")
        db.add(cg)
        db.commit()
        db.add(NotificationSettings(caregiver_id=cg.id, email_address=email))
        db.commit()
    if not cg.children:
        db.add(ChildProfile(
            caregiver_id=cg.id, nickname="Sami", age_band="7-9", language="en", communication_style="short_literal",
            sensory_preferences=["sound_sensitive", "likes_deep_pressure"], known_triggers=["sudden loud noises", "crowded rooms"],
            calming_activities=["headphones", "breathing", "squeeze"],
            trusted_contacts=[{"name": "Mum", "relation": "parent", "phone": "", "notify": False},
                              {"name": "Ms. Lina", "relation": "teacher", "phone": "", "notify": False}],
            ui_preferences={"low_stimulation": False, "reduced_motion": False, "large_text": False},
            emergency_number="112", consent_profile=True, consent_memory=True, consent_updated_at=utcnow()))
        db.commit()
    return email


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--demo", action="store_true")
    args = p.parse_args()
    db = SessionLocal()
    try:
        n = seed_kb(db)
        print(f"knowledge base: {n} documents upserted (status preserved for existing rows)")
        if args.demo:
            print(f"demo caregiver ready: {seed_demo(db)}")
    finally:
        db.close()
