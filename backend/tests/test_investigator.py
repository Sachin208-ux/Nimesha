from agents.investigator import assess

PC = {"verdict": "PC", "confidence": 90}


def _step(tool, data):
    return {
        "tool": tool,
        "ok": True,
        "finding": "",
        "data": data,
    }


def test_catalogued_binary_becomes_eb():
    result = assess(
        PC,
        [
            _step(
                "simbad_object_type",
                {"is_binary": True},
            )
        ],
    )
    assert result["verdict_after"] == "EB"
    assert result["confidence_after"] <= 5


def test_bright_neighbour_lowers_confidence():
    result = assess(
        PC,
        [
            _step(
                "gaia_neighbours",
                {"neighbour_could_cause_dip": True},
            )
        ],
    )
    assert result["verdict_after"] == "PC"
    assert result["confidence_after"] == 63


def test_known_planet_is_noted_and_overrides_binary_flag():
    steps = [
        _step(
            "simbad_object_type",
            {"is_binary": True},
        ),
        _step(
            "known_planets",
            {"matches_published": "Kepler-10 b"},
        ),
    ]
    result = assess(PC, steps)
    assert result["verdict_after"] == "PC"
    assert result["known_planet"] == "Kepler-10 b"
