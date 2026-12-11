"""Live smoke test for configured LLM providers (Gemini and Groq) via llm_client."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import llm_client


class SmokeAck(BaseModel):
    reply: str
    ok: bool


def _run_one(label: str, monkeypatch_gemini: bool = False) -> None:
    llm_client.clear_cache()
    orig_gemini = os.environ.get("GEMINI_API_KEY", "")
    if monkeypatch_gemini:
        os.environ["GEMINI_API_KEY"] = ""
    try:
        out, meta = llm_client.generate_json(
            prompt='Return JSON with reply="OK" and ok=true.',
            schema_model=SmokeAck,
            temperature=0.0,
            user_id=f"smoke-{label}",
        )
        print(
            f"[{label}] ok={out is not None} provider={meta.get('provider_used')} "
            f"model={meta.get('model_used')} latency_ms={meta.get('latency_ms')} "
            f"fallback_reason={meta.get('fallback_reason')}"
        )
    finally:
        if monkeypatch_gemini:
            os.environ["GEMINI_API_KEY"] = orig_gemini


def main() -> None:
    load_dotenv(BACKEND_DIR / ".env")
    print("Configured providers:", [(p["name"], p["model"]) for p in llm_client.get_configured_providers()])
    _run_one("primary_chain")
    if os.getenv("GROQ_API_KEY", "").strip():
        _run_one("groq_direct", monkeypatch_gemini=True)
    else:
        print("[groq_direct] skipped (GROQ_API_KEY not set in backend/.env)")


if __name__ == "__main__":
    main()
