"""Fit a physical transit model (batman) to a detected signal."""

from dataclasses import dataclass

import batman
import numpy as np
from scipy.optimize import least_squares

EARTH_RADII_PER_SUN = 109.2
LIMB_DARKENING = (0.4, 0.25)  # quadratic, typical Sun-like star


@dataclass
class TransitFit:
    period: float
    t0: float
    rp_rs: float  # planet radius / star radius
    a_rs: float  # orbit distance / star radius
    inc: float  # degrees
    depth_ppm: float
    duration_hours: float
    rp_earth: float | None
    fold_phase: list[float]  # hours from mid-transit (binned data, for plots)
    fold_flux: list[float]
    model_phase: list[float]  # hours from mid-transit (smooth model curve)
    model_flux: list[float]
    success: bool


def _light_curve(t, t0, period, rp, a, inc) -> np.ndarray:
    p = batman.TransitParams()
    p.t0, p.per, p.rp, p.a, p.inc = t0, period, rp, a, inc
    p.ecc, p.w = 0.0, 90.0
    p.u, p.limb_dark = list(LIMB_DARKENING), "quadratic"
    return batman.TransitModel(p, t).light_curve(p)


def fold(time: np.ndarray, period: float, t0: float) -> np.ndarray:
    """Days from the nearest mid-transit."""
    return ((time - t0 + 0.5 * period) % period) - 0.5 * period


def _bin(x: np.ndarray, y: np.ndarray, n: int):
    edges = np.linspace(x.min(), x.max(), n + 1)
    idx = np.clip(np.digitize(x, edges) - 1, 0, n - 1)
    counts = np.bincount(idx, minlength=n)
    ok = counts > 0
    xb = np.bincount(idx, x, n)[ok] / counts[ok]
    yb = np.bincount(idx, y, n)[ok] / counts[ok]
    return xb, yb


def a_over_rstar(
    period_days: float,
    star_mass: float = 1.0,
    star_radius: float = 1.0,
) -> float:
    """Kepler's third law: orbit size in units of the star's radius."""
    return (
        215.03
        * star_mass ** (1 / 3)
        * (period_days / 365.25) ** (2 / 3)
        / star_radius
    )


def fit_transit(
    time: np.ndarray,
    flat: np.ndarray,
    period: float,
    t0: float,
    duration: float,
    depth: float,
    star_radius: float | None = None,
    star_mass: float | None = None,
) -> TransitFit:
    phase = fold(time, period, t0)
    window = np.abs(phase) < 2.5 * duration
    x, y = _bin(phase[window], flat[window], 300)

    lower = np.array([-0.5 * duration, 1e-3, 1.5, 70.0])
    upper = np.array([0.5 * duration, 0.5, 300.0, 90.0])
    x0 = np.array(
        [
            0.0,
            np.sqrt(max(depth, 1e-6)),
            a_over_rstar(
                period,
                star_mass or 1.0,
                star_radius or 1.0,
            ),
            89.0,
        ]
    )
    x0 = np.clip(x0, lower + 1e-6, upper - 1e-6)

    def residuals(params):
        dt, rp, a, inc = params
        return _light_curve(x, dt, period, rp, a, inc) - y

    try:
        result = least_squares(residuals, x0, bounds=(lower, upper))
        dt, rp, a, inc = result.x
        ok = bool(result.success)
    except Exception:
        dt, rp, a, inc = x0
        ok = False

    model_x = np.linspace(x.min(), x.max(), 400)
    model_y = _light_curve(model_x, dt, period, rp, a, inc)

    # Total transit duration (T14) from the fitted geometry
    b = a * np.cos(np.radians(inc))
    arg = (
        np.sqrt(max((1 + rp) ** 2 - b**2, 0.0))
        / (a * np.sin(np.radians(inc)))
    )
    duration_days = (
        period / np.pi * np.arcsin(min(arg, 1.0))
        if arg > 0
        else duration
    )

    return TransitFit(
        period=period,
        t0=t0 + dt,
        rp_rs=float(rp),
        a_rs=float(a),
        inc=float(inc),
        depth_ppm=float((1 - model_y.min()) * 1e6),
        duration_hours=float(duration_days * 24),
        rp_earth=(
            float(rp * star_radius * EARTH_RADII_PER_SUN)
            if star_radius
            else None
        ),
        fold_phase=(x * 24).tolist(),
        fold_flux=y.tolist(),
        model_phase=(model_x * 24).tolist(),
        model_flux=model_y.tolist(),
        success=ok,
    )
