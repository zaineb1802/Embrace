"""Embeddings.

`local-hash-v1` is a deterministic, offline embedding: hashed word unigrams/bigrams plus
character 3-5-grams (so it tolerates typos, inflections and Arabic prefixes), sublinear TF,
L2-normalised. It captures lexical/morphological similarity, not deep meaning. It needs no
network and no model download, so tests and offline demos are reproducible.

`gemini` uses Gemini's embedding API with the same dimension (`EMBEDDING_PROVIDER=gemini`).
After switching provider run `python -m scripts.reembed` so stored vectors share one space.
"""
from __future__ import annotations

import hashlib
import math
from typing import List, Sequence

import httpx

from ..config import get_settings
from ..text import normalize

LOCAL_MODEL = "local-hash-v1"


def _bucket(token: str, dim: int) -> tuple[int, float]:
    h = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
    n = int.from_bytes(h, "little")
    return n % dim, (1.0 if (n >> 63) & 1 else -1.0)


def local_embed(text: str, dim: int = 256) -> List[float]:
    t = normalize(text)
    words = t.split()
    feats: dict[str, float] = {}

    def add(tok: str, w: float) -> None:
        feats[tok] = feats.get(tok, 0.0) + w

    for w in words:
        add("w:" + w, 1.0)
        padded = f"#{w}#"
        for n in (3, 4, 5):
            for i in range(max(0, len(padded) - n + 1)):
                add(f"c{n}:" + padded[i : i + n], 0.35)
    for a, b in zip(words, words[1:]):
        add(f"b:{a}_{b}", 1.2)

    vec = [0.0] * dim
    for tok, tf in feats.items():
        idx, sign = _bucket(tok, dim)
        vec[idx] += sign * (1.0 + math.log(tf)) if tf >= 1 else sign * tf
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


class Embedder:
    """Synchronous embedder used by seed scripts, memory and RAG."""

    def __init__(self) -> None:
        s = get_settings()
        self.dim = s.embedding_dim
        self.provider = s.embedding_provider if (s.embedding_provider != "gemini" or s.gemini_api_key) else "local"
        self._settings = s

    @property
    def model_name(self) -> str:
        return LOCAL_MODEL if self.provider == "local" else f"gemini-embedding-001@{self.dim}"

    def embed(self, text: str) -> tuple[List[float], str]:
        """Return (vector, model_name). Falls back to the local model if the provider fails;
        retrieval only compares vectors that share a model name."""
        if self.provider == "gemini":
            try:
                return self._gemini(text), self.model_name
            except Exception:
                pass
        return local_embed(text, self.dim), LOCAL_MODEL

    def _gemini(self, text: str) -> List[float]:
        s = self._settings
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:embedContent"
        body = {"content": {"parts": [{"text": text[:2000]}]}, "outputDimensionality": self.dim}
        r = httpx.post(url, json=body, headers={"x-goog-api-key": s.gemini_api_key}, timeout=10)
        r.raise_for_status()
        vals = r.json()["embedding"]["values"]
        norm = math.sqrt(sum(x * x for x in vals)) or 1.0
        return [x / norm for x in vals]


_embedder: Embedder | None = None


def get_embedder() -> Embedder:
    global _embedder
    if _embedder is None:
        _embedder = Embedder()
    return _embedder


def reset_embedder() -> None:
    global _embedder
    _embedder = None
