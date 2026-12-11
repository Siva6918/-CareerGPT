"""Structured JSON LLM client (Gemini via google-genai primary, Groq optional fallback)."""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from collections import defaultdict, deque
from typing import Any, Type, TypeVar

from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def _check_llm_rate_limit(user_id: str) -> bool:
    limit = int(os.getenv("LLM_RATE_LIMIT", "20") or "20")
    now = time.monotonic()
    with _RATE_LOCK:
        q = _RATE_BUCKETS[user_id]
        while q and now - q[0] > 60.0:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True


def get_configured_providers() -> list[dict[str, str]]:
    """Return configured LLM providers from environment variables (without secrets)."""
    providers: list[dict[str, str]] = []
    if os.getenv("GEMINI_API_KEY", "").strip():
        providers.append({
            "name": "gemini",
            "model": os.getenv("GEMINI_MODEL", "").strip() or "gemini-2.5-flash",
        })
    if os.getenv("GROQ_API_KEY", "").strip():
        providers.append({
            "name": "groq",
            "model": os.getenv("GROQ_MODEL", "").strip() or "llama-3.3-70b-versatile",
        })
    return providers


def _extract_json_text(raw: str) -> str:
    txt = (raw or "").strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", txt)
    if m:
        txt = m.group(1).strip()
    return txt


def _call_gemini(
    prompt: str,
    schema_model: Type[T],
    temperature: float,
    system: str | None,
    model_name: str,
    timeout_s: float,
) -> str:
    from google import genai
    from google.genai import types

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    client = genai.Client(api_key=api_key, http_options={"timeout": int(timeout_s * 1000)})
    cfg = types.GenerateContentConfig(
        temperature=temperature,
        response_mime_type="application/json",
        response_schema=schema_model,
        system_instruction=system or None,
    )
    resp = client.models.generate_content(model=model_name, contents=prompt, config=cfg)
    return resp.text or ""


def _call_groq(
    prompt: str,
    schema_model: Type[T],
    temperature: float,
    system: str | None,
    model_name: str,
    timeout_s: float,
) -> str:
    from groq import Groq

    api_key = os.getenv("GROQ_API_KEY", "").strip()
    client = Groq(api_key=api_key, timeout=timeout_s)
    schema_json = json.dumps(schema_model.model_json_schema())
    sys_msg = (system or "") + f"\nReturn ONLY valid JSON matching this schema: {schema_json}"
    resp = client.chat.completions.create(
        model=model_name,
        temperature=temperature,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": sys_msg.strip()},
            {"role": "user", "content": prompt},
        ],
    )
    return resp.choices[0].message.content or ""


def _is_retryable_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(tok in msg for tok in ("429", "rate limit", "resource_exhausted", "500", "502", "503", "504", "timeout"))


def generate_json(
    prompt: str,
    schema_model: Type[T],
    temperature: float = 0.0,
    system: str | None = None,
    user_id: str = "global",
) -> tuple[T | None, dict[str, Any]]:
    """Call Gemini (then Groq fallback) to produce Pydantic-validated JSON.

    Never logs prompts, transcripts, or API keys.
    """
    t0 = time.perf_counter()
    providers = get_configured_providers()
    if not providers:
        return None, {"provider": None, "model": None, "latency_ms": 0.0, "attempts": 0, "fallback_used": False, "error": "NO_PROVIDER"}

    if not _check_llm_rate_limit(user_id):
        return None, {"provider": None, "model": None, "latency_ms": 0.0, "attempts": 0, "fallback_used": False, "error": "RATE_LIMITED"}

    timeout_s = float(os.getenv("LLM_TIMEOUT_SECONDS", "20") or "20")
    total_attempts = 0

    for p_idx, prov in enumerate(providers):
        p_name = prov["name"]
        m_name = prov["model"]
        caller = _call_gemini if p_name == "gemini" else _call_groq

        for retry in range(3):  # initial + up to 2 retries on 429/5xx
            total_attempts += 1
            try:
                raw_text = caller(prompt, schema_model, temperature, system, m_name, timeout_s)
                cleaned = _extract_json_text(raw_text)
                try:
                    parsed = schema_model.model_validate_json(cleaned)
                    return parsed, {
                        "provider": p_name,
                        "model": m_name,
                        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                        "attempts": total_attempts,
                        "fallback_used": p_idx > 0,
                    }
                except (ValidationError, ValueError) as ve:
                    # One repair retry on invalid JSON/schema
                    total_attempts += 1
                    repair_prompt = (
                        f"{prompt}\n\nYour previous JSON failed validation ({type(ve).__name__}). "
                        "Return ONLY valid JSON strictly matching the required schema."
                    )
                    raw_repair = caller(repair_prompt, schema_model, 0.0, system, m_name, timeout_s)
                    parsed = schema_model.model_validate_json(_extract_json_text(raw_repair))
                    return parsed, {
                        "provider": p_name,
                        "model": m_name,
                        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                        "attempts": total_attempts,
                        "fallback_used": p_idx > 0,
                    }
            except Exception as exc:
                logger.warning("llm_client provider=%s attempt=%d failed: %s", p_name, total_attempts, type(exc).__name__)
                if retry < 2 and _is_retryable_error(exc):
                    time.sleep(0.5 * (2**retry))
                    continue
                break

    return None, {
        "provider": None,
        "model": None,
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        "attempts": total_attempts,
        "fallback_used": len(providers) > 1,
        "error": "ALL_PROVIDERS_FAILED",
    }
