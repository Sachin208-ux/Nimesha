"""Compare template notes with LLM notes (and show when grounding rejects the LLM)."""
from dataclasses import asdict

from agents.explainer import explain
from app.core.logging import setup_logging
from pipeline.orchestrator import process_star

if __name__ == "__main__":
    setup_logging()
    for star in ["Kepler-10", "Kepler-16"]:
        for c in process_star(star, "Kepler").candidates:
            note, source = explain(asdict(c))
            print(f"\n{star} P={c.period_days:.3f} d verdict={c.verdict}")
            print(f"  TEMPLATE: {c.explanation}")
            print(f"  FINAL ({source.upper()}): {note}")
