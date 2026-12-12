import numpy as np

from pipeline.anveshana.search import search

TRUE_PERIOD, TRUE_DEPTH, DURATION = 3.3, 1e-3, 0.12


def make_flat_light_curve():
    rng = np.random.default_rng(7)
    time = np.arange(0, 60, 0.02)
    flux = 1 + rng.normal(0, 3e-4, time.size)
    in_transit = ((time - 1.0) % TRUE_PERIOD) < DURATION
    flux[in_transit] -= TRUE_DEPTH
    return time, flux


def test_finds_correct_period():
    time, flux = make_flat_light_curve()
    signal = search(time, flux, max_period=20)
    assert abs(signal.period - TRUE_PERIOD) / TRUE_PERIOD < 0.01


def test_depth_and_gate():
    time, flux = make_flat_light_curve()
    signal = search(time, flux, max_period=20)
    assert 0.7 * TRUE_DEPTH < signal.depth < 1.3 * TRUE_DEPTH
    assert signal.passes_gate


def test_pure_noise_fails_gate():
    rng = np.random.default_rng(1)
    time = np.arange(0, 60, 0.02)
    flux = 1 + rng.normal(0, 3e-4, time.size)
    assert not search(time, flux, max_period=20).passes_gate
