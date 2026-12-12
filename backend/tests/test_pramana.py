import numpy as np

from pipeline.pramana.injection import inject_and_recover


def test_strong_injection_is_recovered_with_depth_kept():
    rng = np.random.default_rng(21)
    time = np.arange(0, 60, 0.02)
    flux = 1 + rng.normal(0, 2e-4, time.size)
    result = inject_and_recover(
        time,
        flux,
        period=4.0,
        depth_ppm=1500,
    )
    assert result["recovered"]
    assert 0.8 < result["depth_kept"] < 1.2
