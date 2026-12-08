"""Long-term memory and conversation summaries.

Layer 1 (structured profile) lives in child_profiles.
Layer 2 (this module): short memory items about needs, preferences, triggers and calming
strategies that worked, plus rolling per-session summaries. Nothing is stored unless the
caregiver gave memory consent. Raw transcripts are never stored.
"""
from __future__ import annotations

import logging
import re
from typing import List, Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import ChildProfile, ConversationSummary, MemoryItem, utcnow
from ..rag.embeddings import cosine, get_embedder
from ..text import normalize, redact

log = logging.getLogger("embrace.memory")

MAX_ITEMS_PER_CHILD = 200
VALID_KINDS = {"need", "preference", "strategy", "trigger", "note"}


def add_memory(db: Session, child: ChildProfile, kind: str, text: str, source: str) -> Optional[MemoryItem]:
    if not child.consent_memory:
        return None
    if kind not in VALID_KINDS:
        raise ValueError("invalid memory kind")
    clean = redact(text, 300)
    if not clean:
        return None
    existing = db.scalars(select(MemoryItem).where(MemoryItem.child_id == child.id)).all()
    nclean = normalize(clean)
    for m in existing:  # de-duplicate
        if normalize(m.text) == nclean:
            m.use_count += 1
            m.last_used_at = utcnow()
            db.commit()
            return m
    if len(existing) >= MAX_ITEMS_PER_CHILD:  # drop the oldest, least used item
        oldest = sorted(existing, key=lambda m: (m.use_count, m.created_at))[0]
        db.delete(oldest)
    vec, model = get_embedder().embed(clean)
    item = MemoryItem(child_id=child.id, kind=kind, text=clean, source=source, embedding=vec, embedding_model=model)
    db.add(item)
    db.commit()
    return item


def relevant_memories(db: Session, child: ChildProfile, query: str, k: Optional[int] = None) -> List[MemoryItem]:
    if not child.consent_memory:
        return []
    k = k or get_settings().memory_top_k
    items = db.scalars(select(MemoryItem).where(MemoryItem.child_id == child.id)).all()
    if not items:
        return []
    qvec, qmodel = get_embedder().embed(query)
    scored = []
    for m in items:
        sim = cosine(qvec, m.embedding) if (m.embedding and m.embedding_model == qmodel) else 0.0
        bonus = 0.12 if m.kind == "strategy" else 0.0  # successful strategies are always useful context
        scored.append((sim + bonus + min(m.use_count, 5) * 0.01, m))
    scored.sort(key=lambda x: -x[0])
    chosen = [m for _, m in scored[:k]]
    for m in chosen:
        m.last_used_at = utcnow()
    db.commit()
    return chosen


def delete_memory(db: Session, child_id: str, item_id: Optional[str] = None) -> int:
    q = delete(MemoryItem).where(MemoryItem.child_id == child_id)
    if item_id:
        q = q.where(MemoryItem.id == item_id)
    n = db.execute(q).rowcount or 0
    if not item_id:
        n += db.execute(delete(ConversationSummary).where(ConversationSummary.child_id == child_id)).rowcount or 0
    db.commit()
    return n


# ---------- session summaries ----------
def get_summary(db: Session, child: ChildProfile, session_id: str) -> str:
    if not child.consent_memory:
        return ""
    row = db.scalars(
        select(ConversationSummary).where(ConversationSummary.child_id == child.id, ConversationSummary.session_id == session_id)
    ).first()
    return row.summary if row else ""


def latest_summaries(db: Session, child: ChildProfile, limit: int = 2) -> List[str]:
    if not child.consent_memory:
        return []
    rows = db.scalars(
        select(ConversationSummary).where(ConversationSummary.child_id == child.id).order_by(ConversationSummary.updated_at.desc()).limit(limit)
    ).all()
    return [r.summary for r in rows if r.summary]


def save_summary(db: Session, child: ChildProfile, session_id: str, summary: str, turns: int) -> None:
    if not child.consent_memory:
        return
    row = db.scalars(
        select(ConversationSummary).where(ConversationSummary.child_id == child.id, ConversationSummary.session_id == session_id)
    ).first()
    if row is None:
        row = ConversationSummary(child_id=child.id, session_id=session_id)
        db.add(row)
    row.summary, row.turn_count = redact(summary, 600), turns
    db.commit()


def heuristic_summary(previous: str, emotion: Optional[str], child_text: str, topics: List[str]) -> str:
    """Offline fallback summary: feelings and themes only, never verbatim child text."""
    parts = [p for p in [previous] if p]
    bits = []
    if emotion:
        bits.append(f"felt {emotion}")
    if topics:
        bits.append("talked about " + ", ".join(dict.fromkeys(topics)))
    if bits:
        parts.append("Child " + " and ".join(bits) + ".")
    out = " ".join(parts)
    return out[-600:]


_LIKE = re.compile(r"\b(?:i (?:really )?(?:like|love|enjoy)|my favou?rite (?:thing )?is)\s+([\w\s']{3,40})", re.I)
_HELP = re.compile(r"\b([\w\s']{3,40}?)\s+(?:helps|helped|makes me (?:feel )?(?:calm|better))\b", re.I)
_HATE = re.compile(r"\b(?:i (?:hate|don't like|can't stand)|it scares me when)\s+([\w\s']{3,40})", re.I)


def extract_memories_heuristic(child_text: str) -> List[tuple[str, str]]:
    """Very small rule-based extractor (used when no LLM is available)."""
    out: List[tuple[str, str]] = []
    t = child_text.strip()
    if m := _LIKE.search(t):
        out.append(("preference", f"Likes {m.group(1).strip()}"))
    if m := _HELP.search(t):
        out.append(("strategy", f"{m.group(1).strip().capitalize()} helps"))
    if m := _HATE.search(t):
        out.append(("trigger", f"Dislikes {m.group(1).strip()}"))
    return out
