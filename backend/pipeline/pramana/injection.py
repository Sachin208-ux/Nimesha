"""Pramana: inject fake transits into REAL light curves and test if NIMESHA recovers them."""

import numpy as np

from pipeline.anveshana.search import search
from pipeline.fitting.transit_fit import (
    _light_curve,
    a_over_rstar,
    fit_transit,
)
from pipeline.shodhana.clean import clean, window_for_duration


def inject(
    time: np.ndarray,
    flux: np.ndarray,
    period: float,
    depth_ppm: float,
    t0: float,
):
    """Multiply a realistic transit model into the light curve."""
    rp = np.sqrt(depth_ppm / 1e6)
    model = _light_curve(
        time,
        t0,
        period,
        rp,
        a_over_rstar(period),
        89.9,
    )
    return flux * model, float(1 - model.min())


def inject_and_recover(
    time: np.ndarray,
    flux: np.ndarray,
    period: float,
    depth_ppm: float,
) -> dict:
    t0 = float(time[0] + 0.37 * period)
    injected, true_depth = inject(time, flux, period, depth_ppm, t0)

    cleaned = clean(time, injected)
    signal = search(cleaned.time, cleaned.flat)
    recovered = bool(
        signal.passes_gate
        and abs(signal.period - period) / period < 0.01
    )

    depth_kept = None
    if recovered:
        cleaned = clean(
            time,
            injected,
            window_days=window_for_duration(signal.duration),
            ephemeris=(signal.period, signal.t0, signal.duration),
        )
        fit = fit_transit(
            cleaned.time,
            cleaned.flat,
            signal.period,
            signal.t0,
            signal.duration,
            signal.depth,
            star_radius=1.0,
        )
        depth_kept = float((fit.depth_ppm / 1e6) / true_depth)

    return {
        "period": period,
        "depth_ppm": depth_ppm,
        "recovered": recovered,
        "found_period": float(signal.period),
        "snr": float(signal.snr),
        "sde": float(signal.sde),
        "depth_kept": depth_kept,
    }
