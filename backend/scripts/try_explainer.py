"""Compare template notes with grounded LLM notes."""

from dataclasses import asdict

from agents.explainer import explain
from app.core.logging import setup_logging
from pipeline.orchestrator import process_star

if __name__ == "__main__":
    setup_logging()
    for star in ["Kepler-10", "Kepler-16"]:
        for candidate in process_star(star, "Kepler").candidates:
            data = asdict(candidate)
            note, source = explain(data)
            print(
                f"\n{star} P={candidate.period_days:.3f} d "
                f"verdict={candidate.verdict}"
            )
            print(f"  TEMPLATE: {candidate.explanation}")
            print(f"  FINAL ({source.upper()}): {note}")
