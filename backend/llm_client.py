"""LLM client stub for Step 2 (no external API calls yet)."""

from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)


def get_configured_providers() -> list[dict[str, str]]:
    """Return configured LLM providers from environment variables (without secrets)."""
    providers: list[dict[str, str]] = []
    if os.getenv("GEMINI_API_KEY", "").strip():
        providers.append(
            {
                "name": "gemini",
                "model": os.getenv("GEMINI_MODEL", "").strip() or "gemini-2.5-flash",
            }
        )
    if os.getenv("GROQ_API_KEY", "").strip():
        providers.append(
            {
                "name": "groq",
                "model": "llama-3.3-70b-versatile",
            }
        )
    return providers


def generate_json(prompt: str, schema: Any, temperature: float = 0) -> dict[str, Any] | None:
    """Generate structured JSON from an LLM provider. Stubbed for Step 2."""
    _ = (prompt, schema, temperature)
    logger.info("llm_client.generate_json: not implemented")
    return None
