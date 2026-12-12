from agents.explainer import planet_kind, template_explanation


def test_planet_explanation_uses_real_numbers():
    text = template_explanation(
        star_id="Kepler-10",
        period_days=0.8375,
        depth_ppm=186,
        duration_hours=1.8,
        rp_earth=1.47,
        snr=54.5,
        verdict="PC",
        confidence=99,
        tests={"reasons": ["Passed all five physics tests"]},
    )
    assert "0.838 days" in text
    assert "super-Earth" in text
    assert "1.47 Earth radii" in text


def test_false_positive_explains_why():
    text = template_explanation(
        star_id="Kepler-16",
        period_days=41.075,
        depth_ppm=100000,
        duration_hours=7.0,
        rp_earth=29.3,
        snr=113.2,
        verdict="EB",
        confidence=15,
        tests={
            "reasons": [
                "Companion too large for a planet (Rp/R* = 0.35)"
            ]
        },
    )
    assert "eclipsing binary" in text
    assert "not a planet" in text
    assert "Rp/R* = 0.35" in text


def test_planet_kinds():
    assert planet_kind(1.0) == "Earth-size planet"
    assert planet_kind(11.4) == "Jupiter-size planet"
