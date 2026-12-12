"""Run the full orchestrator on one star and print what it found."""

import sys
import time as clock

from app.core.logging import setup_logging
from pipeline.orchestrator import process_star


def print_event(event_type: str, **payload) -> None:
    print(f"  [{event_type}] {payload}")


if __name__ == "__main__":
    setup_logging()
    star = sys.argv[1] if len(sys.argv) > 1 else "Kepler-10"
    mission = sys.argv[2] if len(sys.argv) > 2 else "Kepler"

    start = clock.perf_counter()
    result = process_star(star, mission, on_event=print_event)
    took = clock.perf_counter() - start

    print(
        f"\n{star}: {len(result.candidates)} candidate(s) "
        f"from {result.n_points} points in {took:.0f}s"
    )
    if result.error:
        print(f"ERROR: {result.error}")
    for i, candidate in enumerate(result.candidates, 1):
        rp = (
            f"{candidate.rp_earth:.2f} Re"
            if candidate.rp_earth
            else "n/a"
        )
        print(
            f"  #{i}: P={candidate.period_days:.3f} d | "
            f"depth={candidate.depth_ppm:.0f} ppm | "
            f"dur={candidate.duration_hours:.1f} h | Rp={rp} | "
            f"SNR={candidate.snr:.1f} | SDE={candidate.sde:.1f} | "
            f"plot points={len(candidate.plots['raw_time'])}"
        )
