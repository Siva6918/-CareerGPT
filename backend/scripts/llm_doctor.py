"""Diagnose Gemini and Groq API keys, available models, SDK vs REST calls."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _mask(val: str) -> str:
    v = (val or "").strip()
    if not v:
        return "set=False len=0 prefix=None"
    return f"set=True len={len(v)} prefix={v[:4]}"


def _sanitize_error(msg: str) -> str:
    msg = re.sub(r"(AIza[0-9A-Za-z\-_]{10,}|AQ\.[0-9A-Za-z\-_.]{10,}|gsk_[0-9A-Za-z\-_]{10,})", "<REDACTED_KEY>", msg)
    return msg[:400]


def _classify_error(exc_or_status: Exception | int | str) -> str:
    txt = str(exc_or_status).lower()
    if "401" in txt or "403" in txt or "api_key_invalid" in txt or "invalid_api_key" in txt or "permission" in txt or "unauthorized" in txt:
        return "invalid_key (401/403)"
    if "400" in txt or "invalid argument" in txt:
        return "bad_request_or_key (400)"
    if "404" in txt or "not found" in txt:
        return "model_not_found (404)"
    if "429" in txt or "quota" in txt or "rate" in txt or "resource_exhausted" in txt:
        return "quota_or_rate_limit (429)"
    if "ssl" in txt or "connect" in txt or "timeout" in txt or "dns" in txt or "network" in txt:
        return "network_proxy_ssl"
    return "other"


def check_gemini() -> None:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.5-flash-lite"
    print(f"\n=== GEMINI ({_mask(key)}, configured_model={model}) ===")
    if not key:
        print("  GEMINI_API_KEY is not set.")
        return

    # 1. google-genai SDK: list models + generate_content
    try:
        from google import genai

        client = genai.Client(api_key=key)
        try:
            models = list(client.models.list())
            gen_models = []
            for m in models:
                actions = getattr(m, "supported_actions", None) or []
                name = getattr(m, "name", str(m))
                if not actions or "generateContent" in actions:
                    gen_models.append(name.replace("models/", ""))
            print(f"  SDK models.list() count={len(gen_models)}: {gen_models[:12]}")
        except Exception as exc:
            print(f"  SDK models.list() failed [{_classify_error(exc)}]: {type(exc).__name__}: {_sanitize_error(str(exc))}")

        try:
            resp = client.models.generate_content(model=model, contents="Reply with the word OK")
            print(f"  SDK generate_content({model}) OK: {(resp.text or '').strip()[:40]!r}")
        except Exception as exc:
            print(f"  SDK generate_content({model}) failed [{_classify_error(exc)}]: {type(exc).__name__}: {_sanitize_error(str(exc))}")
    except Exception as exc:
        print(f"  SDK init failed: {type(exc).__name__}: {_sanitize_error(str(exc))}")

    # 2. Plain REST calls: x-goog-api-key header AND ?key= form
    url_base = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {"contents": [{"parts": [{"text": "Reply with the word OK"}]}]}
    for mode_name, url, headers in [
        ("REST x-goog-api-key", url_base, {"x-goog-api-key": key, "Content-Type": "application/json"}),
        ("REST ?key=", f"{url_base}?key={key}", {"Content-Type": "application/json"}),
    ]:
        try:
            r = httpx.post(url, headers=headers, json=payload, timeout=15.0)
            if r.status_code == 200:
                data = r.json()
                txt = data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "").strip()
                print(f"  {mode_name} HTTP 200 OK: {txt[:40]!r}")
            else:
                print(f"  {mode_name} HTTP {r.status_code} [{_classify_error(r.status_code)}]: {_sanitize_error(r.text)}")
        except Exception as exc:
            print(f"  {mode_name} exception [{_classify_error(exc)}]: {_sanitize_error(str(exc))}")


def check_groq() -> None:
    key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", "").strip() or "llama-3.3-70b-versatile"
    print(f"\n=== GROQ ({_mask(key)}, configured_model={model}) ===")
    if not key:
        print("  GROQ_API_KEY is not set.")
        return

    try:
        from groq import Groq

        client = Groq(api_key=key, timeout=15.0)
        try:
            models = client.models.list()
            names = [m.id for m in getattr(models, "data", [])]
            print(f"  SDK models.list() count={len(names)}: {names[:12]}")
        except Exception as exc:
            print(f"  SDK models.list() failed [{_classify_error(exc)}]: {type(exc).__name__}: {_sanitize_error(str(exc))}")

        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": "Reply with the word OK"}],
                temperature=0,
            )
            txt = (resp.choices[0].message.content or "").strip()
            print(f"  SDK chat.completions({model}) OK: {txt[:40]!r}")
        except Exception as exc:
            print(f"  SDK chat.completions({model}) failed [{_classify_error(exc)}]: {type(exc).__name__}: {_sanitize_error(str(exc))}")
    except Exception as exc:
        print(f"  Groq SDK init failed: {type(exc).__name__}: {_sanitize_error(str(exc))}")


def main() -> None:
    load_dotenv(BACKEND_DIR / ".env")
    check_gemini()
    check_groq()


if __name__ == "__main__":
    main()
