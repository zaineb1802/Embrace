"""LLM providers with an ordered fallback chain.

Supported: Gemini (native REST) and any OpenAI-compatible Chat Completions API
(Groq, OpenRouter, or a custom base URL). Providers without a key are skipped.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import List, Optional, Protocol

import httpx

from ..config import Settings, get_settings

log = logging.getLogger("embrace.llm")


@dataclass
class Msg:
    role: str  # "user" | "assistant"
    content: str


class LLMError(Exception):
    pass


class Provider(Protocol):
    name: str

    async def complete(self, system: str, messages: List[Msg], *, max_tokens: int, json_mode: bool, timeout: float) -> str: ...


class GeminiProvider:
    name = "gemini"

    def __init__(self, key: str, model: str):
        self.key, self.model = key, model

    async def complete(self, system, messages, *, max_tokens=512, json_mode=False, timeout=25.0) -> str:
        contents = []
        for m in messages:
            role = "user" if m.role == "user" else "model"
            if not contents and role == "model":
                continue
            if contents and contents[-1]["role"] == role:
                contents[-1]["parts"][0]["text"] += "\n" + m.content
            else:
                contents.append({"role": role, "parts": [{"text": m.content}]})
        config: dict = {"temperature": 0.4, "maxOutputTokens": max_tokens}
        if json_mode:
            config["responseMimeType"] = "application/json"
        if self.model.startswith("gemini-2.5"):
            config["thinkingConfig"] = {"thinkingBudget": 0}
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents, "generationConfig": config,
                "safetySettings": [{"category": c, "threshold": "BLOCK_MEDIUM_AND_ABOVE"} for c in (
                    "HARM_CATEGORY_HARASSMENT", "HARM_CATEGORY_HATE_SPEECH", "HARM_CATEGORY_SEXUALLY_EXPLICIT", "HARM_CATEGORY_DANGEROUS_CONTENT")]}
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        try:
            async with httpx.AsyncClient(timeout=timeout) as c:
                r = await c.post(url, json=body, headers={"x-goog-api-key": self.key})
        except httpx.HTTPError as e:
            raise LLMError(f"gemini unreachable: {type(e).__name__}") from e
        if r.status_code != 200:
            raise LLMError(f"gemini HTTP {r.status_code}")
        try:
            parts = r.json()["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
        except (KeyError, IndexError, ValueError) as e:
            raise LLMError("gemini returned an empty or blocked answer") from e
        if not text:
            raise LLMError("gemini returned empty text")
        return text


def _is_reasoning_model(model: str) -> bool:
    m = model.lower()
    return any(t in m for t in ("gpt-oss", "qwen3", "deepseek-r1", "o3", "o4-mini"))


def _error_message(r: httpx.Response) -> str:
    """Provider's own error text (e.g. 'model does not exist'), shortened; never contains our key."""
    try:
        err = r.json().get("error", {})
        msg = err.get("message", "") if isinstance(err, dict) else str(err)
    except ValueError:
        msg = r.text
    return " ".join(str(msg).split())[:160]


class OpenAICompatProvider:
    def __init__(self, name: str, base_url: str, key: str, model: str):
        self.name, self.base_url, self.key, self.model = name, base_url.rstrip("/"), key, model

    async def complete(self, system, messages, *, max_tokens=512, json_mode=False, timeout=25.0) -> str:
        body: dict = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}] + [{"role": m.role, "content": m.content} for m in messages],
            "temperature": 0.4,
            "max_tokens": max_tokens,
        }
        if _is_reasoning_model(self.model):
            # Reasoning tokens count against max_tokens: keep reasoning short and leave room for the answer.
            body["max_tokens"] = max(max_tokens * 3, 600)
            if self.name == "groq":
                body["reasoning_effort"] = "low"
                body["include_reasoning"] = False
            else:
                body["reasoning"] = {"effort": "low", "exclude": True}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        try:
            async with httpx.AsyncClient(timeout=timeout) as c:
                r = await c.post(f"{self.base_url}/chat/completions", json=body, headers={"Authorization": f"Bearer {self.key}"})
        except httpx.HTTPError as e:
            raise LLMError(f"{self.name} unreachable: {type(e).__name__}") from e
        if r.status_code != 200:
            raise LLMError(f"{self.name} HTTP {r.status_code}: {_error_message(r)}")
        try:
            text = (r.json()["choices"][0]["message"]["content"] or "").strip()
        except (KeyError, IndexError, ValueError) as e:
            raise LLMError(f"{self.name} returned malformed JSON") from e
        if not text:
            raise LLMError(f"{self.name} returned empty text")
        return text


def build_providers(s: Settings) -> List[Provider]:
    out: List[Provider] = []
    for name in s.provider_chain:
        if name == "gemini" and s.gemini_api_key:
            out.append(GeminiProvider(s.gemini_api_key, s.gemini_model))
        elif name == "groq" and s.groq_api_key:
            out.append(OpenAICompatProvider("groq", s.groq_base_url, s.groq_api_key, s.groq_model))
        elif name == "openrouter" and s.openrouter_api_key:
            out.append(OpenAICompatProvider("openrouter", s.openrouter_base_url, s.openrouter_api_key, s.openrouter_model))
        elif name == "openai_compat" and s.openai_compat_api_key and s.openai_compat_base_url and s.openai_compat_model:
            out.append(OpenAICompatProvider("openai_compat", s.openai_compat_base_url, s.openai_compat_api_key, s.openai_compat_model))
    return out


class LLMClient:
    """Tries each configured provider in order; raises LLMError if all fail."""

    def __init__(self, providers: Optional[List[Provider]] = None):
        self.providers = providers if providers is not None else build_providers(get_settings())

    @property
    def available(self) -> bool:
        return bool(self.providers)

    @property
    def names(self) -> List[str]:
        return [p.name for p in self.providers]

    async def complete(self, system: str, messages: List[Msg], *, max_tokens: int = 512, json_mode: bool = False,
                       timeout: Optional[float] = None) -> tuple[str, str]:
        timeout = timeout or get_settings().llm_timeout_seconds
        errors = []
        for p in self.providers:
            try:
                return await p.complete(system, messages, max_tokens=max_tokens, json_mode=json_mode, timeout=timeout), p.name
            except LLMError as e:
                log.warning("llm provider failed", extra={"provider": p.name, "error": str(e)})
                errors.append(str(e))
        raise LLMError("; ".join(errors) or "no LLM provider configured")

    async def complete_json(self, system: str, messages: List[Msg], **kw) -> tuple[dict, str]:
        raw, name = await self.complete(system, messages, json_mode=True, **kw)
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end <= start:
            raise LLMError("model did not return JSON")
        try:
            return json.loads(raw[start : end + 1]), name
        except json.JSONDecodeError as e:
            raise LLMError("model returned invalid JSON") from e
