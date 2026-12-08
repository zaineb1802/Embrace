"""Stage 2: similarity classifier over curated exemplars (nearest-neighbour).

Each input is embedded and compared with danger exemplars (per category) and benign
exemplars. The best danger similarity decides:
  >= high threshold                      -> category level (concern/urgent)
  >= low threshold and beats benign      -> "uncertain" (the pipeline escalates if the LLM
                                            check cannot confirm it is safe)
  otherwise                              -> none
With the default local embedding this is lexical/morphological similarity, not deep
semantics; with EMBEDDING_PROVIDER=gemini it uses model embeddings.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from ..rag.embeddings import cosine, get_embedder

DATA = Path(__file__).resolve().parent / "data" / "exemplars.json"

HIGH = 0.56
LOW = 0.45
BENIGN_MARGIN = 0.04


@dataclass
class ClassifierResult:
    level: str = "none"  # none | uncertain | concern | urgent
    category: Optional[str] = None
    score: float = 0.0
    benign_score: float = 0.0
    scores: Dict[str, float] = field(default_factory=dict)


class SimilarityClassifier:
    def __init__(self, path: Path = DATA):
        data = json.loads(path.read_text(encoding="utf-8"))
        emb = get_embedder()
        self.model = None
        self.danger: List[tuple[str, str, list]] = []
        for cat, spec in data["danger"].items():
            for ex in spec["examples"]:
                vec, model = emb.embed(ex)
                self.model = model
                self.danger.append((cat, spec["level"], vec))
        self.benign = [emb.embed(ex)[0] for ex in data["benign"]]
        self.levels = {cat: spec["level"] for cat, spec in data["danger"].items()}

    def classify(self, text: str) -> ClassifierResult:
        vec, _ = get_embedder().embed(text)
        scores: Dict[str, float] = {}
        for cat, _lvl, ex in self.danger:
            s = cosine(vec, ex)
            if s > scores.get(cat, -1.0):
                scores[cat] = s
        benign = max((cosine(vec, b) for b in self.benign), default=0.0)
        cat = max(scores, key=scores.get) if scores else None
        best = scores.get(cat, 0.0) if cat else 0.0
        res = ClassifierResult(category=cat, score=round(best, 4), benign_score=round(benign, 4),
                               scores={k: round(v, 3) for k, v in scores.items()})
        if best >= HIGH and best >= benign:
            res.level = self.levels[cat]
        elif best >= LOW and best > benign + BENIGN_MARGIN:
            res.level = "uncertain"
        else:
            res.category = None
        return res


_clf: Optional[SimilarityClassifier] = None


def get_classifier() -> SimilarityClassifier:
    global _clf
    if _clf is None:
        _clf = SimilarityClassifier()
    return _clf
