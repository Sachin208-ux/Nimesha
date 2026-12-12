"""Viveka part 2: calibrated LightGBM probability, fused with the physics verdict."""

from functools import lru_cache

import joblib
import numpy as np
import pandas as pd

from app.core.config import BACKEND_DIR

MODEL_PATH = BACKEND_DIR / "models" / "viveka_lgbm.joblib"


@lru_cache(maxsize=1)
def _load_bundle():
    return joblib.load(MODEL_PATH) if MODEL_PATH.exists() else None


def _num(value) -> float:
    return float(value) if value is not None else np.nan  # LightGBM handles NaN natively


def build_features(
    *, period, duration_hours, depth_ppm, impact, snr, star_radius, star_mass, star_teff
) -> dict:
    """The SAME features as scripts/train_viveka.py, computed from NIMESHA's own pipeline."""
    radius, mass = _num(star_radius), _num(star_mass)
    ok_star = radius > 0 and mass > 0
    logg = 4.438 + np.log10(mass / radius**2) if ok_star else np.nan
    a_rs = 215.03 * mass ** (1 / 3) * (period / 365.25) ** (2 / 3) / radius if ok_star else np.nan
    expected_h = (
        period / np.pi * np.arcsin(min(1 / a_rs, 1.0)) * 24 if np.isfinite(a_rs) else np.nan
    )
    return {
        "log_period": np.log10(period),
        "duration_h": duration_hours,
        "log_depth": np.log10(max(depth_ppm, 1.0)),
        "impact": _num(impact),
        "rp_earth": np.sqrt(max(depth_ppm, 0) / 1e6) * radius * 109.2 if radius > 0 else np.nan,
        "log_snr": np.log10(max(snr, 1.0)),
        "teff": _num(star_teff),
        "logg": logg,
        "star_radius": radius,
        "duration_ratio": duration_hours / expected_h
        if np.isfinite(expected_h) and expected_h
        else np.nan,
    }


def ml_probability(features: dict) -> float | None:
    """Calibrated probability that the signal is a real planet. None if no model is trained."""
    bundle = _load_bundle()
    if bundle is None:
        return None
    frame = pd.DataFrame([features])[bundle["features"]]
    raw = bundle["model"].predict_proba(frame)[:, 1]
    return float(bundle["calibrator"].predict(raw)[0])


def fuse(physics_verdict: str, physics_confidence: int, ml_prob: float | None) -> int:
    """Physics can veto; ML ranks. Rejected signals keep the LOWER of the two scores."""
    if ml_prob is None:
        return physics_confidence
    ml_score = int(round(100 * min(ml_prob, 0.99)))
    return ml_score if physics_verdict == "PC" else min(physics_confidence, ml_score)
