"""Investigator agent: LLM plans catalogue checks; fixed rules assess them."""

import json

from agents.llm import chat_json
from agents.tools.catalog_tools import TOOLS

TOOL_NAMES = list(TOOLS)
MAX_STEPS = 3

PLANNER_PROMPT = (
    "You are NIMESHA's Investigator. Given a transit candidate's evidence, choose which "
    "catalogue checks to run, most useful first. Tools: simbad_object_type (is the star a "
    "catalogued binary?), gaia_neighbours (could a nearby star cause the dip?), known_planets "
    "(is there a published planet at this period?). Return the tools and one short reason."
)
PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "tools": {
            "type": "array",
            "items": {
                "type": "string",
                "enum": TOOL_NAMES,
            },
        },
        "reason": {"type": "string"},
    },
    "required": ["tools", "reason"],
}


def plan(candidate: dict) -> tuple[list[str], str, str]:
    """Return (tools, reason, source). Source is 'llm' or 'rules'."""
    evidence = {
        key: candidate.get(key)
        for key in (
            "star_id",
            "mission",
            "period_days",
            "depth_ppm",
            "rp_earth",
            "verdict",
            "confidence",
        )
    }
    evidence["reasons"] = (
        candidate.get("tests") or {}
    ).get("reasons", [])
    answer = chat_json(
        PLANNER_PROMPT,
        "EVIDENCE:\n" + json.dumps(evidence, default=str),
        PLAN_SCHEMA,
    )

    tools = [
        tool
        for tool in (answer or {}).get("tools", [])
        if tool in TOOLS
    ]
    tools = list(dict.fromkeys(tools))[:MAX_STEPS]
    if not tools:
        return (
            TOOL_NAMES,
            "Default plan: run every check",
            "rules",
        )
    return (
        tools,
        str((answer or {}).get("reason", ""))[:200],
        "llm",
    )


def assess(candidate: dict, steps: list[dict]) -> dict:
    """Fixed, auditable rules turn tool evidence into a verdict update."""
    verdict = candidate.get("verdict")
    confidence = int(candidate.get("confidence") or 0)
    notes: list[str] = []
    found = {
        step["tool"]: step["data"]
        for step in steps
        if step["ok"]
    }

    simbad = found.get("simbad_object_type", {})
    gaia = found.get("gaia_neighbours", {})
    known = found.get("known_planets", {})
    known_planet = known.get("matches_published")

    if simbad.get("is_binary") and not known_planet:
        verdict, confidence = "EB", min(confidence, 5)
        notes.append(
            "Star is a catalogued eclipsing binary in SIMBAD"
        )
    if gaia.get("neighbour_could_cause_dip") and verdict == "PC":
        confidence = int(round(confidence * 0.7))
        notes.append(
            "A nearby star is bright enough to cause this dip: "
            "possible blend"
        )
    if known_planet:
        notes.append(
            f"Independent re-detection of the published planet "
            f"{known_planet}"
        )
    if not notes:
        notes.append(
            "Catalogue checks found nothing that changes the verdict"
        )

    return {
        "verdict_after": verdict,
        "confidence_after": confidence,
        "known_planet": known_planet,
        "notes": notes,
    }


def investigate(candidate: dict) -> dict:
    tools, reason, plan_source = plan(candidate)
    steps = [
        TOOLS[name](candidate["star_id"], candidate)
        for name in tools
    ]
    assessment = assess(candidate, steps)
    return {
        "plan": tools,
        "plan_reason": reason,
        "plan_source": plan_source,
        "steps": steps,
        "verdict_before": candidate.get("verdict"),
        "confidence_before": candidate.get("confidence"),
        **assessment,
    }
