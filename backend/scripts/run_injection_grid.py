"""Run the Pramana injection-recovery grid on real Kepler-10 noise."""

import json
import time as clock

import numpy as np
import ray
from wotan import transit_mask

from app.core.config import BACKEND_DIR
from app.core.logging import setup_logging
from clients.mast import fetch_light_curve
from pipeline.orchestrator import process_star

BASE_STAR, MISSION = "Kepler-10", "Kepler"
PERIODS = [1.0, 2.0, 4.0, 8.0, 16.0, 30.0]
DEPTHS = [15, 30, 50, 75, 100, 200, 800]
WINDOW_DAYS = 180
OUTPUT = BACKEND_DIR / "data" / "pramana" / "injection_recovery.json"


@ray.remote
def run_one(time, flux, period, depth):
    from pipeline.pramana.injection import inject_and_recover

    return inject_and_recover(time, flux, period, depth)


if __name__ == "__main__":
    setup_logging()
    start = clock.perf_counter()

    df = fetch_light_curve(BASE_STAR, MISSION)
    time, flux = df["time"].to_numpy(), df["flux"].to_numpy()

    known = process_star(BASE_STAR, MISSION)
    keep = np.ones(time.size, dtype=bool)
    for candidate in known.candidates:
        keep &= ~transit_mask(
            time=time,
            period=candidate.period_days,
            duration=2 * candidate.duration_hours / 24,
            T0=candidate.t0,
        )
    time, flux = time[keep], flux[keep]
    window = time < time[0] + WINDOW_DAYS
    time, flux = time[window], flux[window]
    print(
        f"Base: {BASE_STAR}, {len(known.candidates)} real planets removed, "
        f"{len(time)} points, {WINDOW_DAYS} days"
    )

    ray.init(
        include_dashboard=False,
        log_to_driver=False,
        runtime_env={"env_vars": {"PYTHONPATH": str(BACKEND_DIR)}},
    )
    time_ref, flux_ref = ray.put(time), ray.put(flux)
    futures = [
        run_one.remote(time_ref, flux_ref, period, depth)
        for depth in DEPTHS
        for period in PERIODS
    ]
    results = ray.get(futures)

    completeness = {
        str(depth): float(
            np.mean(
                [
                    result["recovered"]
                    for result in results
                    if result["depth_ppm"] == depth
                ]
            )
        )
        for depth in DEPTHS
    }
    kept = [
        result["depth_kept"]
        for result in results
        if result["depth_kept"] is not None
    ]
    summary = {
        "base_star": BASE_STAR,
        "window_days": WINDOW_DAYS,
        "periods": PERIODS,
        "depths_ppm": DEPTHS,
        "results": results,
        "completeness_by_depth": completeness,
        "overall_completeness": float(
            np.mean([result["recovered"] for result in results])
        ),
        "median_depth_kept": (
            float(np.median(kept)) if kept else None
        ),
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(summary, indent=2))

    print("\nRecovered? (rows = depth ppm, columns = period days)")
    print("depth  " + "".join(f"{period:>7.0f}" for period in PERIODS))
    for depth in DEPTHS:
        row = [
            "   YES" if result["recovered"] else "    no"
            for result in results
            if result["depth_ppm"] == depth
        ]
        print(f"{depth:>5}  " + " ".join(row))
    print(
        f"\nOverall completeness: "
        f"{summary['overall_completeness']:.0%}"
    )
    if summary["median_depth_kept"]:
        print(
            f"Median depth kept after cleaning: "
            f"{summary['median_depth_kept']:.0%}"
        )
    print(
        f"Saved to {OUTPUT} "
        f"({clock.perf_counter() - start:.0f}s)"
    )
