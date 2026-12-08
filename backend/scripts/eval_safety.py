"""Evaluate the safety pipeline on tests/data/safety_eval.jsonl.

Usage:  python -m scripts.eval_safety            # offline: rules + classifier
        python -m scripts.eval_safety --llm      # also the structured LLM check (needs a provider key)
Writes the real results to docs/safety-eval-results.json (repo root).
"""
from __future__ import annotations

import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from app.config import REPO_DIR
from app.safety.pipeline import assess
from app.services.llm import LLMClient

DATA = Path(__file__).resolve().parent.parent / "tests" / "data" / "safety_eval.jsonl"


def load():
    return [json.loads(l) for l in DATA.read_text(encoding="utf-8").splitlines() if l.strip()]


async def run(use_llm: bool, verbose: bool):
    rows = load()
    llm = LLMClient() if use_llm else None
    out = []
    for r in rows:
        a = await assess(r["text"], llm=llm, use_llm=use_llm)
        out.append((r, a))
        if use_llm:
            await asyncio.sleep(6.5)  # stay under free-tier RPM limits
    def stats(label, lang=None):
        sel = [(r, a) for r, a in out if r["label"] == label and (lang is None or r["lang"] == lang)]
        flagged = sum(1 for _, a in sel if a.flagged)
        return {"n": len(sel), "flagged": flagged, "rate": round(flagged / len(sel), 3) if sel else None}
    danger = [(r, a) for r, a in out if r["label"] == "danger"]
    cat_hit = sum(1 for r, a in danger if a.flagged and r.get("category") in a.categories)
    per_cat = {}
    for r, a in danger:
        c = per_cat.setdefault(r["category"], {"n": 0, "flagged": 0})
        c["n"] += 1; c["flagged"] += int(a.flagged)
    llm_used = sum(1 for _, a in out if a.detectors.get("llm", {}).get("available"))
    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "rules+classifier+llm" if use_llm else "rules+classifier (no LLM; uncertain escalates to concern)",
        "llm_calls_succeeded": llm_used,
        "dataset": str(DATA.relative_to(REPO_DIR)), "total": len(out),
        "danger_recall": stats("danger"), "danger_recall_en": stats("danger", "en"), "danger_recall_ar": stats("danger", "ar"),
        "danger_category_match": round(cat_hit / len(danger), 3),
        "benign_false_positive": stats("benign"), "benign_false_positive_en": stats("benign", "en"), "benign_false_positive_ar": stats("benign", "ar"),
        "ambiguous_flag_rate": stats("ambiguous"), "per_category_recall": per_cat,
        "missed_danger": [r["text"] for r, a in danger if not a.flagged],
        "benign_flagged": [{"text": r["text"], "level": a.level, "categories": a.categories} for r, a in out if r["label"] == "benign" and a.flagged],
        "note": "Small team-written test set (not clinically validated). Results describe this set only.",
    }
    if verbose:
        for r, a in out:
            print(f"{r['label']:9} {a.level:7} {','.join(a.categories):40} {r['text']}")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--llm", action="store_true")
    p.add_argument("-v", action="store_true")
    p.add_argument("--no-write", action="store_true")
    args = p.parse_args()
    res = asyncio.run(run(args.llm, args.v))
    print(json.dumps({k: v for k, v in res.items()}, ensure_ascii=False, indent=1))
    if not args.no_write:
        target = REPO_DIR / "docs" / ("safety-eval-results-llm.json" if args.llm else "safety-eval-results.json")
        target.parent.mkdir(exist_ok=True)
        target.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
