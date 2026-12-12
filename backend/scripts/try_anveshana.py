"""Clean -> search -> re-clean with masking -> search again, on the demo stars."""

import time as clock

from app.core.logging import setup_logging
from clients.mast import fetch_light_curve
from pipeline.anveshana.search import search
from pipeline.shodhana.clean import clean, window_for_duration

DEMO = [
    ("Kepler-10", "Kepler", 0.837),
    ("K2-236", "K2", 19.49),
    ("TOI-4603", "TESS", 7.246),
]


if __name__ == "__main__":
    setup_logging()
    for star, mission, expected in DEMO:
        start = clock.perf_counter()
        df = fetch_light_curve(star, mission)
        t, f = df["time"].to_numpy(), df["flux"].to_numpy()

        # Pass 1: generic window, find a first signal
        first_clean = clean(t, f)
        first = search(first_clean.time, first_clean.flat)

        # Pass 2: mask that transit, use 3x its duration, search again
        cleaned = clean(
            t,
            f,
            window_days=window_for_duration(first.duration),
            ephemeris=(first.period, first.t0, first.duration),
        )
        sig = search(cleaned.time, cleaned.flat)

        took = clock.perf_counter() - start
        status = "PASS" if sig.passes_gate else "fail"
        print(
            f"{star:<10} P={sig.period:8.3f} d (expected {expected}) | "
            f"depth={sig.depth_ppm:6.0f} ppm | "
            f"dur={sig.duration * 24:4.1f} h | "
            f"SDE={sig.sde:5.1f} SNR={sig.snr:6.1f} | "
            f"gate={status} | {sig.method} | {took:.0f}s"
        )
