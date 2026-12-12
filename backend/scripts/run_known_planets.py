"""Pramana: run NIMESHA on PUBLISHED planets and a known eclipsing binary."""

import json
import time as clock

import ray

from app.core.config import BACKEND_DIR
from app.core.logging import setup_logging

KNOWN_PLANETS = [
    ("Kepler-10", "Kepler", 0.8375, "Kepler-10 b"),
    ("Kepler-10", "Kepler", 45.294, "Kepler-10 c"),
    ("Kepler-1", "Kepler", 2.4706, "Kepler-1 b (TrES-2 b)"),
    ("Kepler-2", "Kepler", 2.2047, "Kepler-2 b (HAT-P-7 b)"),
    ("Kepler-6", "Kepler", 3.2347, "Kepler-6 b"),
    ("Kepler-7", "Kepler", 4.8855, "Kepler-7 b"),
    ("Kepler-8", "Kepler", 3.5225, "Kepler-8 b"),
    ("K2-236", "K2", 19.492, "K2-236 b (PRL, India's first)"),
    ("TOI-4603", "TESS", 7.2460, "TOI-4603 b (PRL)"),
]
KNOWN_FALSE_POSITIVES = [
    ("Kepler-16", "Kepler", "eclipsing binary"),
]

OUTPUT = BACKEND_DIR / "data" / "pramana" / "known_planets.json"


@ray.remote
def run_star(star: str, mission: str) -> dict:
    from dataclasses import asdict

    from pipeline.orchestrator import process_star

    result = asdict(process_star(star, mission))
    for candidate in result["candidates"]:
        candidate.pop("plots", None)
    return result


def matches(period: float, target: float) -> bool:
    return abs(period - target) / target < 0.01


if __name__ == "__main__":
    setup_logging()
    start = clock.perf_counter()
    ray.init(
        include_dashboard=False,
        log_to_driver=False,
        runtime_env={"env_vars": {"PYTHONPATH": str(BACKEND_DIR)}},
    )

    stars = sorted(
        {(star, mission) for star, mission, *_ in KNOWN_PLANETS}
        | {(star, mission) for star, mission, _ in KNOWN_FALSE_POSITIVES}
    )
    results = dict(
        zip(
            stars,
            ray.get([run_star.remote(star, mission) for star, mission in stars]),
            strict=True,
        )
    )

    planet_rows = []
    for star, mission, period, label in KNOWN_PLANETS:
        candidates = results[(star, mission)]["candidates"]
        hit = next(
            (
                candidate
                for candidate in candidates
                if matches(candidate["period_days"], period)
            ),
            None,
        )
        planet_rows.append(
            {
                "planet": label,
                "published_period": period,
                "found": hit is not None,
                "found_period": hit["period_days"] if hit else None,
                "verdict": hit["verdict"] if hit else None,
                "confidence": hit["confidence"] if hit else None,
                "rp_earth": hit["rp_earth"] if hit else None,
                "error": results[(star, mission)]["error"],
            }
        )

    fp_rows = []
    for star, mission, kind in KNOWN_FALSE_POSITIVES:
        candidates = results[(star, mission)]["candidates"]
        called_planet = any(
            candidate["verdict"] == "PC"
            for candidate in candidates
        )
        fp_rows.append(
            {
                "star": star,
                "kind": kind,
                "correctly_rejected": not called_planet,
                "verdicts": [
                    candidate["verdict"]
                    for candidate in candidates
                ],
            }
        )

    found = sum(row["found"] for row in planet_rows)
    confirmed_pc = sum(
        row["found"] and row["verdict"] == "PC"
        for row in planet_rows
    )
    summary = {
        "planets": planet_rows,
        "false_positives": fp_rows,
        "recovered": found,
        "recovered_as_pc": confirmed_pc,
        "total": len(planet_rows),
        "false_positives_rejected": sum(
            row["correctly_rejected"] for row in fp_rows
        ),
        "false_positives_total": len(fp_rows),
    }
    OUTPUT.write_text(json.dumps(summary, indent=2))

    print(
        f"{'Planet':<32}{'Published':>10}{'Found':>10}"
        f"  Verdict  Conf   Rp(Re)"
    )
    for row in planet_rows:
        found_period = (
            f"{row['found_period']:.4f}"
            if row["found"]
            else "-"
        )
        rp = f"{row['rp_earth']:.2f}" if row["rp_earth"] else "-"
        print(
            f"{row['planet']:<32}"
            f"{row['published_period']:>10.4f}"
            f"{found_period:>10}  "
            f"{str(row['verdict']):<7}  "
            f"{str(row['confidence']):<5}  {rp}"
            + (f"  ERROR: {row['error']}" if row["error"] else "")
        )
    for row in fp_rows:
        status = (
            "correctly REJECTED"
            if row["correctly_rejected"]
            else "WRONGLY called PC"
        )
        print(
            f"{row['star']} ({row['kind']}): "
            f"{status} {row['verdicts']}"
        )
    print(
        f"\nRecovered {found}/{len(planet_rows)} published planets "
        f"({confirmed_pc} as PC); "
        f"rejected {summary['false_positives_rejected']}/"
        f"{len(fp_rows)} known false positives"
    )
    print(
        f"Saved to {OUTPUT} "
        f"({clock.perf_counter() - start:.0f}s)"
    )
