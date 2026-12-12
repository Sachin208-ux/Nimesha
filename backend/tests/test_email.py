from notifications.email import build_run_email

CANDIDATES = [
    {
        "star_id": "Kepler-10",
        "period_days": 0.8375,
        "rp_earth": 1.47,
        "verdict": "PC",
        "confidence": 99,
        "explanation": "A super-Earth <candidate>.",
    },
    {
        "star_id": "Kepler-16",
        "period_days": 41.075,
        "rp_earth": 29.3,
        "verdict": "EB",
        "confidence": 15,
        "explanation": "Eclipsing binary.",
    },
]


def test_subject_counts_strong_candidates():
    subject, _ = build_run_email(
        "run-1",
        ["Kepler-10", "Kepler-16"],
        CANDIDATES,
        80,
    )
    assert "2 candidate(s)" in subject
    assert "1 strong planet candidate(s)" in subject


def test_body_escapes_html():
    _, body = build_run_email(
        "run-1",
        ["Kepler-10"],
        CANDIDATES,
        80,
    )
    assert "&lt;candidate&gt;" in body
    assert "<candidate>" not in body
