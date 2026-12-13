import numpy as np
import pytest

from pipeline.viveka import shape_live


def _synthetic_box_transit() -> tuple[np.ndarray, np.ndarray, float, float, float]:
    time = np.arange(0, 20, 0.01)
    period, t0, duration_hours = 2.0, 0.5, 2.4
    phase = np.remainder(time - t0 + period / 2, period) - period / 2
    flux = np.ones_like(time)
    flux[np.abs(phase) <= duration_hours / 48] -= 0.01
    return time, flux, period, t0, duration_hours


def test_build_views_matches_astronet_shapes_and_normalization() -> None:
    views = shape_live.build_views(*_synthetic_box_transit())
    local_view, global_view = views

    assert local_view.shape == (201,)
    assert global_view.shape == (2001,)
    assert np.isfinite(local_view).all()
    assert np.isfinite(global_view).all()
    assert local_view.min() == pytest.approx(-1)
    assert global_view.min() == pytest.approx(-1)
    assert np.median(local_view) == pytest.approx(0)
    assert np.median(global_view) == pytest.approx(0)


def test_shape_probability_scores_with_saved_model_or_returns_none_if_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    if shape_live.MODEL_PATH.is_file():
        probability = shape_live.shape_probability(*_synthetic_box_transit())
        assert probability is not None
        assert 0 <= probability <= 1
    else:
        monkeypatch.setattr(shape_live, "MODEL_PATH", tmp_path / "missing.joblib")
        probability = shape_live.shape_probability(*_synthetic_box_transit())
        assert probability is None


def test_shape_probability_returns_none_when_model_file_is_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    monkeypatch.setattr(shape_live, "MODEL_PATH", tmp_path / "missing.joblib")

    assert shape_live.shape_probability(*_synthetic_box_transit()) is None
