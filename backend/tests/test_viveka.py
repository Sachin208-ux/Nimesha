import numpy as np

from pipeline.fitting.transit_fit import _light_curve, fit_transit
from pipeline.viveka.physics import run_physics_tests


def _vet(time, flux, period, t0, duration, depth):
    fit = fit_transit(
        time,
        flux,
        period,
        t0,
        duration,
        depth,
        star_radius=1.0,
        star_mass=1.0,
    )
    return run_physics_tests(
        time,
        flux,
        period,
        fit.t0,
        duration,
        fit,
        1.0,
        1.0,
        "Kepler",
        snr=40,
    )


def test_real_planet_passes():
    rng = np.random.default_rng(5)
    time = np.arange(0, 40, 0.01)
    flux = (
        _light_curve(time, 1.5, 3.0, 0.1, 9.0, 89.5)
        + rng.normal(0, 2e-4, time.size)
    )
    result = _vet(time, flux, 3.0, 1.5, 0.15, 0.01)
    assert result.verdict == "PC"
    assert result.confidence > 50


def test_eclipsing_binary_caught_by_odd_even():
    rng = np.random.default_rng(6)
    time = np.arange(0, 40, 0.01)
    flux = 1 + rng.normal(0, 3e-4, time.size)
    phase = ((time - 1.0 + 1.0) % 2.0) - 1.0
    epoch = np.round((time - 1.0) / 2.0).astype(int)
    in_eclipse = np.abs(phase) < 0.06
    flux[in_eclipse & (epoch % 2 == 1)] -= 0.012
    flux[in_eclipse & (epoch % 2 == 0)] -= 0.006
    result = _vet(time, flux, 2.0, 1.0, 0.12, 0.009)
    assert result.verdict == "EB"
    assert any("Odd and even" in reason for reason in result.reasons)


def test_real_planet_with_red_noise_is_not_called_eb():
    """Long period, few transits, correlated noise: the case that fooled the old test."""
    rng = np.random.default_rng(11)
    time = np.arange(0, 120, 0.02)
    red_noise = np.convolve(
        rng.normal(0, 4e-4, time.size),
        np.ones(25) / 25,
        mode="same",
    )
    flux = (
        _light_curve(time, 5.0, 15.0, 0.03, 25.0, 89.8)
        + red_noise
        + rng.normal(0, 2e-4, time.size)
    )
    result = _vet(time, flux, 15.0, 5.0, 0.25, 0.0009)
    assert result.verdict != "EB"
