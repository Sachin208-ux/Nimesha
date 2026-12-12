"""The single gateway to the local LLM (Ollama)."""

import json

import httpx

from app.core.config import get_settings
from app.core.logging import log


def is_available() -> bool:
    settings = get_settings()
    if not settings.llm_enabled:
        return False
    try:
        response = httpx.get(
            f"{settings.ollama_url}/api/tags",
            timeout=2.0,
        )
        return response.status_code == 200
    except Exception:
        return False


def chat_json(
    system: str,
    user: str,
    schema: dict,
    timeout: float = 60.0,
) -> dict | None:
    """Ask the LLM for JSON. Return None on any failure."""
    settings = get_settings()
    if not settings.llm_enabled:
        return None
    try:
        response = httpx.post(
            f"{settings.ollama_url}/api/chat",
            json={
                "model": settings.ollama_model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "format": schema,
                "stream": False,
                "options": {"temperature": 0.1},
            },
            timeout=timeout,
        )
        response.raise_for_status()
        return json.loads(response.json()["message"]["content"])
    except Exception as exc:
        log.warning(
            "llm_call_failed",
            model=settings.ollama_model,
            error=str(exc),
        )
        return None
