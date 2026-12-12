"""Explainer: plain-English vetting notes, built ONLY from computed numbers.

This template is the guaranteed fallback. The Ollama-based Explainer
rewrites it more naturally, but must never add facts that aren't here.
"""

VERDICT_LABELS = {
    "EB": "an eclipsing binary star",
    "SYS": "an instrumental artefact",
    "SPOT": "stellar activity (starspots)",
    "OTHER": "a false positive of another kind",
}


def planet_kind(rp_earth: float | None) -> str:
    if rp_earth is None:
        return "planet"
    if rp_earth < 1.25:
        return "Earth-size planet"
    if rp_earth < 2.0:
        return "super-Earth"
    if rp_earth < 4.0:
        return "sub-Neptune"
    if rp_earth < 10.0:
        return "Neptune-to-Saturn-size planet"
    return "Jupiter-size planet"


def template_explanation(
    *,
    star_id: str,
    period_days: float,
    depth_ppm: float,
    duration_hours: float,
    rp_earth: float | None,
    snr: float,
    verdict: str,
    confidence: int,
    tests: dict,
) -> str:
    reasons = tests.get("reasons", [])
    summary = (
        f"{star_id}: a {depth_ppm:.0f} ppm dip every {period_days:.3f} days, "
        f"lasting {duration_hours:.1f} h (SNR {snr:.1f})."
    )

    if verdict == "PC":
        size = (
            f" of about {rp_earth:.2f} Earth radii"
            if rp_earth
            else ""
        )
        detail = f" Consistent with a {planet_kind(rp_earth)}{size}."
        if reasons:
            detail += " " + "; ".join(reasons) + "."
    else:
        label = VERDICT_LABELS.get(verdict, "a false positive")
        detail = (
            f" Likely {label}, not a planet: "
            + "; ".join(reasons)
            + "."
        )

    return f"{summary}{detail} Confidence: {confidence}/100."
