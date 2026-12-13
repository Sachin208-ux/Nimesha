"""Build AstroNet-compatible views and score candidates with the saved shape model."""

from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from app.core.logging import log

MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "viveka_shape.joblib"
GLOBAL_VIEW_BINS = 2001
LOCAL_VIEW_BINS = 201
LOCAL_BIN_WIDTH_FACTOR = 0.16
LOCAL_WINDOW_DURATIONS = 4


def rebin_view(view: np.ndarray, bins: int) -> np.ndarray:
    """Re-bin a view using the same equal-index means used by the trainer."""
    values = np.asarray(view, dtype=float).reshape(-1)
    if bins < 1 or bins > len(values):
        raise ValueError(f"Cannot re-bin {len(values)} values into {bins} bins")
    edges = np.linspace(0, len(values), bins + 1).astype(int)
    return np.array(
        [values[start:end].mean() for start, end in zip(edges[:-1], edges[1:], strict=True)]
    )


def _generate_view(
    folded_time: np.ndarray,
    flux: np.ndarray,
    *,
    bins: int,
    bin_width: float,
    t_min: float,
    t_max: float,
) -> np.ndarray:
    span = t_max - t_min
    if bins < 2 or bin_width <= 0 or bin_width >= span:
        raise ValueError("Invalid AstroNet view bin configuration")

    spacing = (span - bin_width) / (bins - 1)
    view = np.full(bins, np.median(flux), dtype=float)
    for index in range(bins):
        bin_min = t_min + index * spacing
        start = np.searchsorted(folded_time, bin_min, side="left")
        end = np.searchsorted(folded_time, bin_min + bin_width, side="left")
        if end > start:
            view[index] = np.median(flux[start:end])

    view -= np.median(view)
    scale = abs(float(np.min(view)))
    if not np.isfinite(scale) or scale == 0:
        raise ValueError("Light curve has no measurable transit depth")
    view /= scale
    return view


def build_views(
    time: np.ndarray,
    flux: np.ndarray,
    period: float,
    t0: float,
    duration_hours: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Return normalized (local 201-bin, global 2001-bin) AstroNet views."""
    times = np.asarray(time, dtype=float).reshape(-1)
    values = np.asarray(flux, dtype=float).reshape(-1)
    if len(times) != len(values):
        raise ValueError("time and flux must have the same number of samples")

    finite = np.isfinite(times) & np.isfinite(values)
    times, values = times[finite], values[finite]
    if len(times) < 2 or period <= 0 or duration_hours <= 0:
        raise ValueError("At least two finite samples and positive ephemeris values are required")

    duration = duration_hours / 24
    folded_time = np.remainder(times - t0 + period / 2, period) - period / 2
    order = np.argsort(folded_time)
    folded_time, values = folded_time[order], values[order]

    local_view = _generate_view(
        folded_time,
        values,
        bins=LOCAL_VIEW_BINS,
        bin_width=duration * LOCAL_BIN_WIDTH_FACTOR,
        t_min=max(-period / 2, -duration * LOCAL_WINDOW_DURATIONS),
        t_max=min(period / 2, duration * LOCAL_WINDOW_DURATIONS),
    )
    global_view = _generate_view(
        folded_time,
        values,
        bins=GLOBAL_VIEW_BINS,
        bin_width=period / GLOBAL_VIEW_BINS,
        t_min=-period / 2,
        t_max=period / 2,
    )
    return local_view, global_view


@lru_cache(maxsize=1)
def _load_model(model_path: Path) -> dict[str, Any]:
    return joblib.load(model_path)


def shape_probability(
    time: np.ndarray,
    flux: np.ndarray,
    period: float,
    t0: float,
    duration_hours: float,
) -> float | None:
    """Return the calibrated shape-model probability, or None when scoring fails."""
    try:
        bundle = _load_model(MODEL_PATH)
        local_view, global_view = build_views(time, flux, period, t0, duration_hours)
        local_bins = int(bundle["local_bins"])
        global_bins = int(bundle["global_bins"])
        if len(local_view) != local_bins:
            raise ValueError(f"Model expects {local_bins} local bins, got {len(local_view)}")

        features = np.concatenate((local_view, rebin_view(global_view, global_bins)))
        model = bundle["model"]
        expected_features = getattr(model, "n_features_in_", len(features))
        if expected_features != len(features):
            raise ValueError(
                f"Model expects {expected_features} features, got {len(features)}"
            )

        probability = float(model.predict_proba(features.reshape(1, -1))[0, 1])
        calibrator = bundle.get("calibrator")
        if calibrator is not None:
            probability = float(calibrator.predict([probability])[0])
        if not np.isfinite(probability):
            raise ValueError("Shape model returned a non-finite probability")
        return float(np.clip(probability, 0, 1))
    except Exception as exc:
        log.warning("shape_probability_failed", error=str(exc))
        return None
