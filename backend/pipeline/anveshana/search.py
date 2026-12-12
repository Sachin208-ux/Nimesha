"""Anveshana (search): find repeating transit dips with BLS, refine with TLS."""

from dataclasses import dataclass

import numpy as np
from astropy.timeseries import BoxLeastSquares
from transitleastsquares import transitleastsquares

SDE_THRESHOLD = 7.0
SNR_THRESHOLD = 7.1  # Kepler pipeline standard (Jenkins et al. 2010)
DURATIONS = np.array([0.04, 0.06, 0.08, 0.12, 0.16, 0.24, 0.32])  # days


@dataclass
class TransitSignal:
    period: float  # days
    t0: float  # mid-transit time
    duration: float  # days
    depth: float  # fractional (0.001 = 1000 ppm)
    snr: float
    sde: float
    n_transits: int
    method: str  # "BLS+TLS" or "BLS"

    @property
    def depth_ppm(self) -> float:
        return self.depth * 1e6

    @property
    def passes_gate(self) -> bool:
        return self.sde > SDE_THRESHOLD and self.snr > SNR_THRESHOLD


def bin_light_curve(time: np.ndarray, flux: np.ndarray, bin_days: float):
    """Average points into fixed time bins (speeds up the search a lot)."""
    idx = np.floor((time - time[0]) / bin_days).astype(int)
    counts = np.bincount(idx)
    ok = counts > 0
    t = np.bincount(idx, weights=time)[ok] / counts[ok]
    f = np.bincount(idx, weights=flux)[ok] / counts[ok]
    return t, f


def _period_grid(
    baseline: float,
    min_period: float,
    max_period: float,
) -> np.ndarray:
    # Equal relative precision at every period (max drift ~0.02 d over the baseline)
    n = int(
        np.clip(
            np.log(max_period / min_period) * baseline / 0.02,
            5000,
            60000,
        )
    )
    return np.exp(np.linspace(np.log(min_period), np.log(max_period), n))


def search(
    time: np.ndarray,
    flat: np.ndarray,
    min_period: float = 0.5,
    max_period: float | None = None,
    bin_minutes: float = 30.0,
    tls_threads: int = 1,
) -> TransitSignal:
    """Find the strongest periodic transit in a cleaned (flattened) light curve."""
    t, f = bin_light_curve(time, flat, bin_minutes / 1440)
    baseline = t.max() - t.min()
    if max_period is None:
        max_period = min(baseline / 2, 50.0)

    # Stage 1: BLS over the full period range
    bls = BoxLeastSquares(t, f)
    periods = _period_grid(baseline, min_period, max_period)
    result = bls.power(periods, DURATIONS[DURATIONS < min_period])
    power = result.power
    best = int(np.argmax(power))
    sde = float((power[best] - power.mean()) / power.std())

    signal = TransitSignal(
        period=float(result.period[best]),
        t0=float(result.transit_time[best]),
        duration=float(result.duration[best]),
        depth=float(result.depth[best]),
        snr=float(result.depth_snr[best]),
        sde=sde,
        n_transits=int(baseline / result.period[best]),
        method="BLS",
    )

    # Stage 2: TLS refinement in a narrow window around the BLS peak.
    # SDE stays from BLS: it must be measured against the FULL periodogram.
    try:
        tls = transitleastsquares(t, f)
        r = tls.power(
            period_min=0.97 * signal.period,
            period_max=1.03 * signal.period,
            oversampling_factor=5,
            duration_grid_step=1.1,
            use_threads=tls_threads,
            show_progress_bar=False,
        )
        if np.isfinite(r.period) and np.isfinite(r.snr):
            signal = TransitSignal(
                period=float(r.period),
                t0=float(r.T0),
                duration=float(r.duration),
                depth=float(1 - r.depth),
                snr=float(r.snr),
                sde=sde,
                n_transits=int(r.transit_count),
                method="BLS+TLS",
            )
    except Exception:
        pass

    return signal
