"""Conservative, high-recall safety pipeline.

  1. deterministic rules        (always)
  2. similarity classifier      (always)
  3. structured LLM check       (when a provider is configured and SAFETY_LLM_CHECK=true)

Combination: the final level is the MAXIMUM of the stages. If the classifier is uncertain
and the LLM cannot confirm the text is safe (unavailable or flags it), we escalate to at
least "concern". Any disagreement is recorded in `detectors` for the audit trail.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import List, Optional

from ..config import get_settings
from ..services.llm import LLMClient
from .classifier import get_classifier
from .llm_check import llm_safety_check
from .rules import LEVELS, evaluate


@dataclass
class SafetyAssessment:
    level: str = "none"
    categories: List[str] = field(default_factory=list)
    detectors: dict = field(default_factory=dict)
    disagreement: bool = False

    @property
    def flagged(self) -> bool:
        return self.level != "none"


def _max(a: str, b: str) -> str:
    return a if LEVELS[a] >= LEVELS[b] else b


def assess_offline(text: str) -> SafetyAssessment:
    """Rules + classifier only (used for model output checks and offline evaluation)."""
    r = evaluate(text)
    c = get_classifier().classify(text)
    level = r.level
    cats = list(r.categories)
    if c.level in ("concern", "urgent"):
        level = _max(level, c.level)
        if c.category and c.category not in cats:
            cats.append(c.category)
    return SafetyAssessment(level, cats, {"rules": asdict(r), "classifier": asdict(c)})


async def assess(text: str, llm: Optional[LLMClient] = None, use_llm: Optional[bool] = None) -> SafetyAssessment:
    s = get_settings()
    use_llm = s.safety_llm_check if use_llm is None else use_llm
    base = assess_offline(text)
    r = base.detectors["rules"]
    c = base.detectors["classifier"]
    level, cats = base.level, list(base.categories)

    llm_res = None
    if use_llm and llm is not None and llm.available and text.strip():
        llm_res = await llm_safety_check(llm, text, s.safety_llm_timeout_seconds)
        base.detectors["llm"] = asdict(llm_res)
        if llm_res.available and llm_res.level:
            level = _max(level, llm_res.level)
            for cat in llm_res.categories:
                if cat not in cats:
                    cats.append(cat)
    else:
        base.detectors["llm"] = {"available": False, "error": "disabled or no provider"}

    llm_ok = bool(llm_res and llm_res.available)
    if c["level"] == "uncertain":
        if not llm_ok or (llm_res and llm_res.level != "none"):
            level = _max(level, "concern")
            if c["category"] and c["category"] not in cats:
                cats.append(c["category"])

    votes = [r["level"] != "none", c["level"] not in ("none",)]
    if llm_ok:
        votes.append(llm_res.level != "none")
    disagreement = len(set(votes)) > 1
    if level != "none" and not cats:
        cats = ["immediate_danger"]
    return SafetyAssessment(level, cats, base.detectors, disagreement)
