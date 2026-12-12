"""The single gateway to the local LLM (Ollama). Every failure returns None, never raises,
so the science pipeline keeps working with template fallbacks if the LLM is down."""
import json

import httpx

from app.core.config import get_settings
from app.core.logging import log


def is_available() -> bool:
    settings = get_settings()
    if not settings.llm_enabled:
        return False
    try:
        return httpx.get(f"{settings.ollama_url}/api/tags", timeout=2.0).status_code == 200
    except Exception:
        return False


def chat_json(system: str, user: str, schema: dict, timeout: float = 60.0) -> dict | None:
    """Ask the LLM for a JSON answer that must match `schema`. Returns None on any failure."""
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
                "format": schema,  # Ollama structured output: forces valid JSON
                "stream": False,
                "options": {"temperature": 0.1},  # low = consistent, factual
            },
            timeout=timeout,
        )
        response.raise_for_status()
        return json.loads(response.json()["message"]["content"])
    except Exception as exc:
        log.warning("llm_call_failed", model=settings.ollama_model, error=str(exc))
        return None
