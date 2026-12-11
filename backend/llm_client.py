"""Structured JSON LLM client (Gemini via google-genai primary, Groq optional fallback)."""

from __future__ import annotations

import hashlib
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

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
CACHE_TTL_SECONDS = 600.0
CACHE_MAX_ENTRIES = 256

_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_CACHE_LOCK = threading.Lock()
_RESPONSE_CACHE: dict[str, tuple[float, BaseModel, dict[str, Any]]] = {}


def clear_cache() -> None:
    with _CACHE_LOCK:
        _RESPONSE_CACHE.clear()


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
            "model": os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL,
        })
    if os.getenv("GROQ_API_KEY", "").strip():
        providers.append({
            "name": "groq",
            "model": os.getenv("GROQ_MODEL", "").strip() or DEFAULT_GROQ_MODEL,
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
    return any(tok in msg for tok in ("429", "rate limit", "resource_exhausted", "500", "502", "503", "504", "timeout", "timed out"))


def _classify_reason(exc: Exception) -> str:
    msg = str(exc).lower()
    if "429" in msg or "rate" in msg or "resource_exhausted" in msg or "quota" in msg:
        return "rate_limit_429"
    if "timeout" in msg or "timed out" in msg:
        return "timeout"
    if "404" in msg or "not found" in msg:
        return "model_not_found_404"
    if "401" in msg or "403" in msg or "api_key" in msg or "unauthorized" in msg:
        return "auth_error"
    return type(exc).__name__


def _cache_key(prompt: str, schema_model: Type[T], system: str | None, temperature: float) -> str:
    raw = f"{schema_model.__name__}|{temperature}|{system or ''}|{prompt}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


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

    if os.getenv("CAREERGPT_NO_LLM", "").strip() == "1":
        return None, {
            "provider": None,
            "provider_used": None,
            "model": None,
            "model_used": None,
            "latency_ms": 0.0,
            "attempts": 0,
            "fallback_used": True,
            "fallback_reason": "NO_LLM_MODE",
            "error": "NO_LLM_MODE",
        }

    c_key = _cache_key(prompt, schema_model, system, temperature) if temperature == 0.0 else None
    if c_key is not None:
        now_m = time.monotonic()
        with _CACHE_LOCK:
            cached = _RESPONSE_CACHE.get(c_key)
            if cached and (now_m - cached[0]) < CACHE_TTL_SECONDS:
                _, parsed_obj, cached_meta = cached
                return parsed_obj, {**cached_meta, "cached": True, "latency_ms": 0.0}

    providers = get_configured_providers()
    if not providers:
        return None, {
            "provider": None,
            "provider_used": None,
            "model": None,
            "model_used": None,
            "latency_ms": 0.0,
            "attempts": 0,
            "fallback_used": False,
            "fallback_reason": "NO_PROVIDER",
            "error": "NO_PROVIDER",
        }

    if not _check_llm_rate_limit(user_id):
        return None, {
            "provider": None,
            "provider_used": None,
            "model": None,
            "model_used": None,
            "latency_ms": 0.0,
            "attempts": 0,
            "fallback_used": False,
            "fallback_reason": "RATE_LIMITED",
            "error": "RATE_LIMITED",
        }

    timeout_s = float(os.getenv("LLM_TIMEOUT_SECONDS", "20") or "20")
    total_attempts = 0
    last_reason: str | None = None

    for p_idx, prov in enumerate(providers):
        p_name = prov["name"]
        m_name = prov["model"]
        caller = _call_gemini if p_name == "gemini" else _call_groq

        for retry in range(2):  # initial + 1 retry on 429/timeout/5xx
            total_attempts += 1
            try:
                raw_text = caller(prompt, schema_model, temperature, system, m_name, timeout_s)
                cleaned = _extract_json_text(raw_text)
                try:
                    parsed = schema_model.model_validate_json(cleaned)
                except (ValidationError, ValueError) as ve:
                    # One repair retry on invalid JSON/schema
                    total_attempts += 1
                    repair_prompt = (
                        f"{prompt}\n\nYour previous JSON failed validation ({type(ve).__name__}). "
                        "Return ONLY valid JSON strictly matching the required schema."
                    )
                    raw_repair = caller(repair_prompt, schema_model, 0.0, system, m_name, timeout_s)
                    parsed = schema_model.model_validate_json(_extract_json_text(raw_repair))

                meta = {
                    "provider": p_name,
                    "provider_used": p_name,
                    "model": m_name,
                    "model_used": m_name,
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                    "attempts": total_attempts,
                    "fallback_used": p_idx > 0,
                    "fallback_reason": last_reason if p_idx > 0 else None,
                    "cached": False,
                }
                if c_key is not None:
                    with _CACHE_LOCK:
                        if len(_RESPONSE_CACHE) >= CACHE_MAX_ENTRIES:
                            oldest = next(iter(_RESPONSE_CACHE))
                            _RESPONSE_CACHE.pop(oldest, None)
                        _RESPONSE_CACHE[c_key] = (time.monotonic(), parsed, meta)
                return parsed, meta
            except Exception as exc:
                last_reason = f"{p_name}:{_classify_reason(exc)}"
                logger.warning("llm_client provider=%s attempt=%d failed: %s", p_name, total_attempts, _classify_reason(exc))
                if retry == 0 and _is_retryable_error(exc):
                    time.sleep(0.5)
                    continue
                break

    return None, {
        "provider": None,
        "provider_used": None,
        "model": None,
        "model_used": None,
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        "attempts": total_attempts,
        "fallback_used": len(providers) > 1,
        "fallback_reason": last_reason or "ALL_PROVIDERS_FAILED",
        "error": "ALL_PROVIDERS_FAILED",
    }
