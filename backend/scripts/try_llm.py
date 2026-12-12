import time

from agents.llm import chat_json, is_available
from app.core.config import get_settings

if __name__ == "__main__":
    print(
        f"Model: {get_settings().ollama_model} "
        f"| Ollama reachable: {is_available()}"
    )
    start = time.perf_counter()
    answer = chat_json(
        system="You are a concise astronomy assistant.",
        user="In one sentence, what is a transiting exoplanet?",
        schema={
            "type": "object",
            "properties": {
                "answer": {"type": "string"},
            },
            "required": ["answer"],
        },
    )
    print(
        f"Answer ({time.perf_counter() - start:.1f}s): "
        f"{answer}"
    )
