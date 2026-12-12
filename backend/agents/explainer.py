"""Explainer: plain-English vetting notes, built ONLY from computed numbers.

This template is the guaranteed fallback. The Ollama-based Explainer
rewrites it more naturally, but must never add facts that aren't here.
"""

import json
import re

from agents.llm import chat_json
from app.core.logging import log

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


# ----- LLM Explainer with grounding check -----

NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
ALWAYS_ALLOWED = {float(n) for n in range(0, 11)} | {100.0}

SYSTEM_PROMPT = (
    "You are NIMESHA's Explainer. Write a short note (2-3 sentences, at most 70 words) "
    "for an astronomer reviewing an exoplanet transit candidate. Rules: use ONLY facts and "
    "numbers that appear in the EVIDENCE JSON; never invent or estimate numbers; never change "
    "the verdict; if the verdict is PC, call it a planet candidate (not a confirmed planet); "
    "otherwise explain the main reason it is likely not a planet. Plain English."
)
NOTE_SCHEMA = {
    "type": "object",
    "properties": {"note": {"type": "string"}},
    "required": ["note"],
}
EVIDENCE_KEYS = [
    "star_id",
    "mission",
    "period_days",
    "depth_ppm",
    "duration_hours",
    "rp_earth",
    "snr",
    "sde",
    "star_radius",
    "star_teff",
    "verdict",
    "confidence",
]


def _numbers_in(obj) -> list[float]:
    """Every number in the evidence, including numbers inside text."""
    if isinstance(obj, bool):
        return []
    if isinstance(obj, int | float):
        return [float(obj)]
    if isinstance(obj, str):
        return [
            float(number)
            for number in NUMBER.findall(obj)
        ]
    if isinstance(obj, dict):
        return [
            number
            for value in obj.values()
            for number in _numbers_in(value)
        ]
    if isinstance(obj, list):
        return [
            number
            for value in obj
            for number in _numbers_in(value)
        ]
    return []


def ungrounded_numbers(text: str, evidence: dict) -> list[str]:
    """Numbers in text that do not come from evidence."""
    known = _numbers_in(evidence)
    invented = []
    for token in NUMBER.findall(text.replace(",", "")):
        value = float(token)
        if value in ALWAYS_ALLOWED:
            continue
        decimals = (
            len(token.split(".")[1])
            if "." in token
            else 0
        )
        tolerance = 0.5 * 10 ** (-decimals)
        if any(
            abs(value - known_value) <= tolerance
            or (
                known_value
                and abs(value - known_value) / abs(known_value) < 0.01
            )
            for known_value in known
        ):
            continue
        invented.append(token)
    return invented


def _rounded(value):
    return (
        round(value, 4)
        if isinstance(value, float)
        else value
    )


def build_evidence(candidate: dict) -> dict:
    evidence = {
        key: _rounded(candidate[key])
        for key in EVIDENCE_KEYS
        if candidate.get(key) is not None
    }
    tests = candidate.get("tests") or {}
    evidence["reasons"] = tests.get("reasons", [])
    verdict = candidate.get("verdict")
    evidence["verdict_meaning"] = (
        "a planet candidate (not yet confirmed)"
        if verdict == "PC"
        else VERDICT_LABELS.get(verdict, "a false positive")
    )
    evidence["passed_all_tests"] = (
        verdict == "PC"
        and evidence["reasons"]
        == ["Passed all five physics tests"]
    )
    evidence["tests"] = {
        key: _rounded(value)
        for key, value in tests.items()
        if key not in ("reasons", "explanation_source")
        and value is not None
    }
    return evidence


# Words the note MUST contain for each verdict, and phrases that contradict it
REQUIRED_WORDS = {
    "PC": ("planet candidate",),
    "EB": ("binary",),
    "SYS": ("instrument", "systematic", "artefact", "artifact"),
    "SPOT": ("spot", "activity"),
    "OTHER": ("false positive",),
}
CONTRADICTIONS = {
    "PC": (
        "eclipsing binary",
        "not a planet",
        "false positive",
        "confirmed planet",
    ),
    "REJECTED": (
        "passed all",
        "passing all",
        "passes all",
        "confirmed planet",
    ),
}


def verdict_problems(note: str, verdict: str | None) -> list[str]:
    """Reasons the note misstates the verdict. Empty list = consistent."""
    text = note.lower()
    problems = []
    required = REQUIRED_WORDS.get(verdict or "", ())
    if required and not any(word in text for word in required):
        problems.append(f"does not state the verdict ({verdict})")
    banned = (
        CONTRADICTIONS["PC"]
        if verdict == "PC"
        else CONTRADICTIONS["REJECTED"]
    )
    for phrase in banned:
        if phrase in text:
            problems.append(f"contradicts the verdict: '{phrase}'")
    return problems


def explain(candidate: dict) -> tuple[str, str]:
    """Return (note, source): 'llm' or 'template'."""
    template = candidate.get("explanation") or ""
    evidence = build_evidence(candidate)
    answer = chat_json(
        SYSTEM_PROMPT,
        "EVIDENCE:\n" + json.dumps(evidence),
        NOTE_SCHEMA,
    )
    note = (answer or {}).get("note", "").strip()

    if not note or len(note) > 600:
        return template, "template"
    invented = ungrounded_numbers(note, evidence)
    if invented:
        log.warning(
            "explainer_rejected_ungrounded",
            star=candidate.get("star_id"),
            numbers=invented,
        )
        return template, "template"
    problems = verdict_problems(note, candidate.get("verdict"))
    if problems:
        log.warning(
            "explainer_rejected_inconsistent",
            star=candidate.get("star_id"),
            problems=problems,
        )
        return template, "template"
    return note, "llm"
