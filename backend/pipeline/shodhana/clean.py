"""Shodhana (purification): clean a light curve without erasing transits."""

from dataclasses import dataclass

import numpy as np
from wotan import flatten, transit_mask

MAD_TO_SIGMA = 1.4826  # converts median absolute deviation to standard deviation


@dataclass
class CleanedLightCurve:
    time: np.ndarray
    flux: np.ndarray  # normalised flux after clipping (before detrending)
    flat: np.ndarray  # detrended flux, baseline ~1.0
    trend: np.ndarray  # the stellar trend that was removed
    n_clipped: int
    window_days: float


def window_for_duration(duration_days: float) -> float:
    """Biweight window = 3x the transit duration, so the filter can't flatten the dip."""
    return max(3.0 * duration_days, 0.5)


def _detrend(
    time: np.ndarray,
    flux: np.ndarray,
    window_days: float,
    mask: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    if mask is None or not mask.any():
        flat, trend = flatten(
            time,
            flux,
            method="biweight",
            window_length=window_days,
            return_trend=True,
        )
        return flat, trend

    # Compute the trend only from out-of-transit points, then fill it in across the transits
    _, trend_out = flatten(
        time[~mask],
        flux[~mask],
        method="biweight",
        window_length=window_days,
        return_trend=True,
    )
    ok = np.isfinite(trend_out)
    trend = np.interp(time, time[~mask][ok], trend_out[ok])
    return flux / trend, trend


def trim_gap_edges(
    time: np.ndarray,
    gap_days: float = 0.5,
    trim_days: float = 0.25,
) -> np.ndarray:
    """Drop the first few hours after each data gap (thermal settling / bad pointing)."""
    starts = np.r_[time[0], time[1:][np.diff(time) > gap_days]]
    keep = np.ones(time.size, dtype=bool)
    for start in starts:
        keep &= ~((time >= start) & (time < start + trim_days))
    return keep


def clean(
    time: np.ndarray,
    flux: np.ndarray,
    window_days: float = 1.5,
    sigma: float = 4.0,
    ephemeris: tuple[float, float, float] | None = None,
) -> CleanedLightCurve:
    """
    Clean a light curve.

    ephemeris: optional (period_days, t0, duration_days) of a known transit.
    When given, those points are masked while the trend is computed (iterative masking).
    """
    order = np.argsort(time)
    time, flux = np.asarray(time)[order], np.asarray(flux)[order]
    finite = np.isfinite(time) & np.isfinite(flux)
    time, flux = time[finite], flux[finite]
    flux = flux / np.nanmedian(flux)
    edge_ok = trim_gap_edges(time)
    time, flux = time[edge_ok], flux[edge_ok]

    # Pass 1: rough detrend, then clip only UPWARD outliers (flares, cosmic rays)
    flat, _ = _detrend(time, flux, window_days)
    residual = flat - np.nanmedian(flat)
    mad = np.nanmedian(np.abs(residual)) * MAD_TO_SIGMA
    keep = np.isfinite(flat) & ~(residual > sigma * mad)
    n_clipped = int((~keep).sum())
    time, flux = time[keep], flux[keep]

    # Pass 2: final detrend, masking known transits if we have an ephemeris
    mask = None
    if ephemeris is not None:
        period, t0, duration = ephemeris
        mask = transit_mask(
            time=time,
            period=period,
            duration=1.5 * duration,
            T0=t0,
        )

    flat, trend = _detrend(time, flux, window_days, mask)
    good = np.isfinite(flat)
    return CleanedLightCurve(
        time=time[good],
        flux=flux[good],
        flat=flat[good],
        trend=trend[good],
        n_clipped=n_clipped,
        window_days=window_days,
    )
