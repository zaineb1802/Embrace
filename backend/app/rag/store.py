"""Retrieval over curated, reviewed knowledge (kb_documents with status='approved').

Hybrid scoring = cosine(query, doc) + small boosts for emotion tag and keyword matches.
On PostgreSQL the candidate set is pre-ranked by pgvector (`<=>`); on SQLite all approved
documents for the language are scored in Python (the curated set is small).
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..config import BACKEND_DIR, get_settings
from ..models import KbDocument, utcnow
from ..text import normalize
from .embeddings import cosine, get_embedder

log = logging.getLogger("embrace.rag")
SEED_FILE = BACKEND_DIR / "data" / "support_kb.json"


@dataclass
class Retrieved:
    id: str
    title: str
    content: str
    action: str
    score: float


def _doc_text(title: str, content: str, tags: list, keywords: list) -> str:
    return f"{title}. {content} {' '.join(tags)} {' '.join(keywords)}"


def seed_kb(db: Session, path: Path = SEED_FILE, status: str = "approved") -> int:
    """Idempotent upsert of the curated seed. Existing review status is preserved."""
    data = json.loads(path.read_text(encoding="utf-8"))
    emb = get_embedder()
    n = 0
    for d in data["documents"]:
        for lang in ("en", "ar"):
            title, content = d["title"][lang], d["content"][lang]
            row = db.get(KbDocument, {"id": d["id"], "lang": lang})
            vec, model = emb.embed(_doc_text(title, content, d["tags"], d.get("keywords", [])))
            tags = list(dict.fromkeys(d["tags"] + [normalize(k) for k in d.get("keywords", [])]))
            if row is None:
                row = KbDocument(id=d["id"], lang=lang, status=status, source="Embrace curated seed (pending specialist review)")
                db.add(row)
            row.title, row.content, row.tags, row.action = title, content, tags, d["action"]
            row.embedding, row.embedding_model = vec, model
            n += 1
    db.commit()
    return n


def retrieve(db: Session, query: str, lang: str, emotion: Optional[str] = None, k: Optional[int] = None) -> List[Retrieved]:
    s = get_settings()
    k = k or s.rag_top_k
    emb = get_embedder()
    qvec, qmodel = emb.embed(query or emotion or "")
    nq = normalize(query)

    rows: List[KbDocument]
    if not s.is_sqlite and db.bind is not None and db.bind.dialect.name == "postgresql":
        ids = db.execute(
            text(
                "SELECT id FROM kb_documents WHERE status='approved' AND lang=:lang AND embedding_model=:m "
                "ORDER BY embedding <=> CAST(:q AS vector) LIMIT 25"
            ),
            {"lang": lang, "m": qmodel, "q": json.dumps(qvec)},
        ).scalars().all()
        rows = list(db.scalars(select(KbDocument).where(KbDocument.lang == lang, KbDocument.id.in_(ids))))
        # include keyword/tag candidates that vector search may have missed
        rows += [r for r in db.scalars(select(KbDocument).where(KbDocument.status == "approved", KbDocument.lang == lang)) if r.id not in ids]
    else:
        rows = list(db.scalars(select(KbDocument).where(KbDocument.status == "approved", KbDocument.lang == lang)))

    scored: List[Retrieved] = []
    for r in rows:
        score = cosine(qvec, r.embedding) if (r.embedding and r.embedding_model == qmodel) else 0.0
        if emotion and emotion in (r.tags or []):
            score += 0.15
        score += 0.2 * sum(1 for t in (r.tags or []) if len(t) > 2 and f" {t} " in f" {nq} ")
        if score >= s.rag_min_score:
            scored.append(Retrieved(r.id, r.title, r.content, r.action, round(score, 4)))
    scored.sort(key=lambda x: -x.score)
    return scored[:k]


def review_document(db: Session, doc_id: str, lang: str, status: str, reviewer: str) -> KbDocument:
    row = db.get(KbDocument, {"id": doc_id, "lang": lang})
    if row is None:
        raise KeyError(doc_id)
    row.status, row.reviewed_by, row.reviewed_at = status, reviewer, utcnow()
    db.commit()
    return row
