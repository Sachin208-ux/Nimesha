import numpy as np

from pipeline.shodhana.clean import clean

TRUE_DEPTH = 1e-3  # 1000 ppm
PERIOD, T_START, DURATION = 3.0, 1.0, 0.1  # days


def make_light_curve():
    """Spotted star (1% wobble) + noise + 1000 ppm transits + 3 flares."""
    rng = np.random.default_rng(42)
    time = np.arange(0, 30, 0.02)
    flux = (
        1
        + 0.01 * np.sin(2 * np.pi * time / 5)
        + rng.normal(0, 2e-4, time.size)
    )
    in_transit = ((time - T_START) % PERIOD) < DURATION
    flux[in_transit] -= TRUE_DEPTH
    flux[[120, 520, 920]] += 0.02  # flares, outside transits
    return time, flux


def measured_depth(result) -> float:
    in_transit = ((result.time - T_START) % PERIOD) < DURATION
    return 1 - np.median(result.flat[in_transit])


def test_flares_are_clipped():
    time, flux = make_light_curve()
    assert clean(time, flux).n_clipped >= 3


def test_first_pass_keeps_most_of_the_depth():
    time, flux = make_light_curve()
    assert measured_depth(clean(time, flux)) > 0.8 * TRUE_DEPTH


def test_masking_preserves_full_depth():
    time, flux = make_light_curve()
    result = clean(
        time,
        flux,
        ephemeris=(PERIOD, T_START + DURATION / 2, DURATION),
    )
    assert 0.9 * TRUE_DEPTH < measured_depth(result) < 1.1 * TRUE_DEPTH
