import numpy as np

from pipeline.fitting.transit_fit import _light_curve, fit_transit

PERIOD, T0, RP, A, INC = 3.0, 1.5, 0.10, 15.0, 89.0


def test_fit_recovers_planet_size():
    rng = np.random.default_rng(3)
    time = np.arange(0, 30, 0.01)
    flux = (
        _light_curve(time, T0, PERIOD, RP, A, INC)
        + rng.normal(0, 2e-4, time.size)
    )

    fit = fit_transit(
        time,
        flux,
        PERIOD,
        T0,
        duration=0.15,
        depth=0.008,
        star_radius=1.0,
    )

    assert fit.success
    assert abs(fit.rp_rs - RP) / RP < 0.10
    assert 9 < fit.rp_earth < 13
