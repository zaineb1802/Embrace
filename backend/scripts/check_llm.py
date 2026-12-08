"""Check every configured LLM provider with one tiny request and report latency.

  python -m scripts.check_llm
Never prints keys.
"""
from __future__ import annotations

import asyncio
import time

from app.config import get_settings
from app.services.llm import LLMError, Msg, build_providers


async def main() -> None:
    s = get_settings()
    providers = build_providers(s)
    if not providers:
        print("No LLM provider key found. Set GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY or OPENAI_COMPAT_* in .env.")
        return
    for p in providers:
        t = time.perf_counter()
        try:
            out = await p.complete("Reply with the single word: ok", [Msg("user", "ping")], max_tokens=20, json_mode=False,
                                   timeout=s.llm_timeout_seconds)
            print(f"[ok]   {p.name}: {time.perf_counter() - t:.1f}s -> {out[:30]!r}")
        except LLMError as e:
            print(f"[fail] {p.name}: {e} ({time.perf_counter() - t:.1f}s)")


if __name__ == "__main__":
    asyncio.run(main())
