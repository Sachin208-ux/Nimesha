"""Pre-download the demo stars so the live demo works offline."""

import time

from app.core.logging import setup_logging
from clients.mast import fetch_light_curve

DEMO_STARS = [
    ("Kepler-10", "Kepler"),  # known planet, P ~ 0.837 d
    ("K2-236", "K2"),  # India's first exoplanet (PRL), P ~ 19.5 d
    ("TOI-4603", "TESS"),  # PRL discovery, P ~ 7.25 d
]


if __name__ == "__main__":
    setup_logging()
    for star, mission in DEMO_STARS:
        start = time.perf_counter()
        try:
            df = fetch_light_curve(star, mission)
            took = time.perf_counter() - start
            print(
                f"OK   {star:<10} {mission:<6} "
                f"{len(df):>7} points  ({took:.1f}s)"
            )
        except Exception as exc:
            print(f"FAIL {star:<10} {mission:<6} {exc}")
