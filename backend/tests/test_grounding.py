from agents.explainer import ungrounded_numbers

EVIDENCE = {
    "star_id": "Kepler-16",
    "period_days": 41.075,
    "depth_ppm": 100000.0,
    "rp_earth": 29.3,
    "confidence": 15,
    "reasons": [
        "Companion too large for a planet (Rp/R* = 0.35)"
    ],
}


def test_grounded_note_passes():
    note = (
        "Kepler-16 shows a dip every 41.08 days; "
        "at 29.3 Earth radii (Rp/R* = 0.35) it is too large."
    )
    assert ungrounded_numbers(note, EVIDENCE) == []


def test_invented_number_is_caught():
    note = (
        "Kepler-16 shows a dip every 41.08 days "
        "with a mass of 3.7 Jupiters."
    )
    assert ungrounded_numbers(note, EVIDENCE) == ["3.7"]


def test_small_counts_are_allowed():
    note = (
        "It failed 2 of the five physics tests; "
        "confidence 15/100."
    )
    assert ungrounded_numbers(note, EVIDENCE) == []


from agents.explainer import verdict_problems  # noqa: E402


def test_the_real_bad_note_is_rejected():
    bad = (
        "Kepler-16 exoplanet candidate likely an eclipsing binary (EB) "
        "due to secondary eclipse despite passing all physics tests."
    )
    assert verdict_problems(bad, "EB") != []


def test_good_eb_note_passes():
    good = (
        "Kepler-16 is likely an eclipsing binary: "
        "the companion is too large for a planet."
    )
    assert verdict_problems(good, "EB") == []


def test_pc_note_claiming_binary_is_rejected():
    assert verdict_problems(
        "This planet candidate is probably an eclipsing binary.",
        "PC",
    ) != []


def test_pc_note_must_not_claim_confirmed():
    assert verdict_problems(
        "Kepler-10 b is a confirmed planet.",
        "PC",
    ) != []
