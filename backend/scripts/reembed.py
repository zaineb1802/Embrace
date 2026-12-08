"""Re-embed knowledge-base documents and memory items with the current EMBEDDING_PROVIDER.

Run after changing EMBEDDING_PROVIDER so all stored vectors share one embedding space:
  python -m scripts.reembed
"""
from __future__ import annotations

from sqlalchemy import select

from app.db import SessionLocal
from app.models import KbDocument, MemoryItem
from app.rag.embeddings import get_embedder

if __name__ == "__main__":
    emb = get_embedder()
    db = SessionLocal()
    n = 0
    try:
        for d in db.scalars(select(KbDocument)):
            d.embedding, d.embedding_model = emb.embed(f"{d.title}. {d.content} {' '.join(d.tags or [])}")
            n += 1
        for m in db.scalars(select(MemoryItem)):
            m.embedding, m.embedding_model = emb.embed(m.text)
            n += 1
        db.commit()
        print(f"re-embedded {n} rows with {emb.model_name}")
    finally:
        db.close()
