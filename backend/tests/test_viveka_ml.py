from pipeline.viveka.ml import fuse


def test_fuse_uses_ml_probability_for_planet_candidate() -> None:
    assert fuse("PC", 80, 0.734) == 73


def test_fuse_keeps_non_planet_physics_verdict_confidence_as_upper_bound() -> None:
    assert fuse("EB", 10, 0.9) == 10
    assert fuse("EB", 80, 0.25) == 25


def test_fuse_uses_physics_confidence_without_trained_model() -> None:
    assert fuse("PC", 65, None) == 65
