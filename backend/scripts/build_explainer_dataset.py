"""Build an AutoScientist fine-tuning dataset for NIMESHA's Explainer from the Kepler KOI table.
Each row: prompt = NIMESHA-style EVIDENCE JSON + instructions; completion = a grounded vetting note.
Every completion is checked with NIMESHA's own guardrails. Split BY STAR (train / held-out test)."""

import json
import random
import re
import sys
from pathlib import Path

import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_DIR / "data" / "adaption"
DEFAULT_KOI_PATH = BACKEND_DIR / "data" / "raw" / "koi_cumulative.csv"
SEED = 7
INSTRUCTION = (
    "You are NIMESHA's Explainer. Write a short note (2-3 sentences, at most 70 words) for an "
    "astronomer reviewing an exoplanet transit candidate. Use ONLY facts and numbers in the "
    "EVIDENCE; never invent numbers; never change the verdict; call a PC a planet candidate "
    "(not confirmed); "
    "otherwise explain the main reason it is likely not a planet."
)
LABELS = {
    "EB": "an eclipsing binary star",
    "SYS": "an instrumental or stellar-variability artefact",
    "OTHER": "a false positive from a nearby or contaminating source",
}

# --- NIMESHA guardrails (same logic as backend/agents/explainer.py) ---
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
ALLOWED = {float(n) for n in range(0, 11)} | {100.0}
REQUIRED = {
    "PC": ("planet candidate",),
    "EB": ("binary",),
    "SYS": ("instrument", "systematic", "artefact", "artifact", "variability"),
    "OTHER": ("false positive",),
}
BANNED_PC = ("eclipsing binary", "not a planet", "false positive", "confirmed planet")
BANNED_REJ = ("passed all", "passing all", "passes all", "confirmed planet")


def numbers_in(obj):
    if isinstance(obj, bool):
        return []
    if isinstance(obj, (int, float)):
        return [float(obj)]
    if isinstance(obj, str):
        return [float(n) for n in NUMBER.findall(obj)]
    if isinstance(obj, dict):
        return [n for v in obj.values() for n in numbers_in(v)]
    if isinstance(obj, list):
        return [n for v in obj for n in numbers_in(v)]
    return []


def passes_guardrails(note, evidence):
    known = numbers_in(evidence)
    for tok in NUMBER.findall(note.replace(",", "")):
        v = float(tok)
        if v in ALLOWED:
            continue
        d = len(tok.split(".")[1]) if "." in tok else 0
        if not any(abs(v - k) <= 0.5 * 10**-d or (k and abs(v - k) / abs(k) < 0.01) for k in known):
            return False
    text, verdict = note.lower(), evidence["verdict"]
    if not any(w in text for w in REQUIRED[verdict]):
        return False
    banned = BANNED_PC if verdict == "PC" else BANNED_REJ
    return not any(p in text for p in banned)


def kind(rp):
    return (
        "Earth-size planet"
        if rp < 1.25
        else "super-Earth"
        if rp < 2
        else "sub-Neptune"
        if rp < 4
        else "Neptune-to-Saturn-size planet"
        if rp < 10
        else "Jupiter-size planet"
    )


def make_row(r):
    if r.koi_disposition == "CONFIRMED":
        verdict, reasons = "PC", ["No false-positive indicators raised"]
    elif r.koi_fpflag_ss == 1:
        verdict, reasons = "EB", ["Secondary eclipse or stellar-binary signature detected"]
    elif r.koi_fpflag_nt == 1:
        verdict, reasons = "SYS", ["Signal is not transit-shaped (variability or instrumental)"]
    elif r.koi_fpflag_co == 1 or r.koi_fpflag_ec == 1:
        verdict, reasons = (
            "OTHER",
            ["Centroid offset or ephemeris match: signal likely from another source"],
        )
    else:
        return None
    vals = [r.koi_period, r.koi_depth, r.koi_duration, r.koi_prad, r.koi_model_snr]
    if any(pd.isna(v) for v in vals) or r.koi_depth <= 0:
        return None
    evidence = {
        "star_id": f"KIC {int(r.kepid)}",
        "mission": "Kepler",
        "period_days": round(float(r.koi_period), 4),
        "depth_ppm": round(float(r.koi_depth), 1),
        "duration_hours": round(float(r.koi_duration), 2),
        "rp_earth": round(float(r.koi_prad), 2),
        "snr": round(float(r.koi_model_snr), 1),
        "star_radius": None if pd.isna(r.koi_srad) else round(float(r.koi_srad), 3),
        "star_teff": None if pd.isna(r.koi_steff) else round(float(r.koi_steff)),
        "verdict": verdict,
        "reasons": reasons,
    }
    evidence = {k: v for k, v in evidence.items() if v is not None}
    e, rng = (
        evidence,
        random.Random(
            int(r.kepid) * 13 + (0 if pd.isna(r.koi_tce_plnt_num) else int(r.koi_tce_plnt_num))
        ),
    )
    p, d, dur, rp, snr = (
        e["period_days"],
        e["depth_ppm"],
        e["duration_hours"],
        e["rp_earth"],
        e["snr"],
    )
    if verdict == "PC":
        options = [
            f"{e['star_id']} shows a {d:.0f} ppm transit every {p:.3f} days, "
            f"lasting {dur:.1f} h (SNR {snr:.1f}). "
            f"This planet candidate is consistent with a {kind(rp)} of about {rp:.2f} Earth radii; "
            "no false-positive indicators were raised.",
            f"Planet candidate: a {kind(rp)} of about {rp:.2f} Earth radii "
            f"on a {p:.3f}-day orbit around {e['star_id']}. "
            f"The {d:.0f} ppm, {dur:.1f} h transit is detected at SNR {snr:.1f}; "
            "follow-up is still needed to confirm it.",
        ]
    else:
        label = LABELS[verdict]
        options = [
            f"{e['star_id']} has a {d:.0f} ppm dip every {p:.3f} days "
            f"(SNR {snr:.1f}), but it is likely {label}, not a planet: "
            f"{reasons[0].lower()}.",
            f"Likely {label} rather than a planet. The {p:.3f}-day, {d:.0f} ppm "
            f"signal on {e['star_id']} was rejected because: "
            f"{reasons[0].lower()}.",
        ]
    note = rng.choice(options)
    if verdict == "OTHER" and "false positive" not in note.lower():
        note = note.replace("not a planet", "a false positive, not a planet")
    if not passes_guardrails(note, evidence):
        return None
    prompt = f"{INSTRUCTION}\n\nEVIDENCE:\n{json.dumps(evidence)}"
    return int(r.kepid), verdict, {"prompt": prompt, "completion": note}


def main(koi_path):
    koi = pd.read_csv(koi_path, comment="#")
    koi = koi[koi["koi_disposition"].isin(["CONFIRMED", "FALSE POSITIVE"])]
    rows = [x for x in (make_row(r) for r in koi.itertuples()) if x]
    stars = sorted({s for s, _, _ in rows})
    random.Random(SEED).shuffle(stars)
    test_stars = set(stars[: int(0.15 * len(stars))])
    train = [row for s, _, row in rows if s not in test_stars]
    test = [row for s, _, row in rows if s in test_stars]
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for name, data in [("explainer_train.jsonl", train), ("explainer_test.jsonl", test)]:
        with (DATA_DIR / name).open("w", encoding="utf-8") as f:
            for row in data:
                f.write(json.dumps(row) + "\n")
    counts = pd.Series([v for _, v, _ in rows]).value_counts().to_dict()
    print(f"rows: {len(rows)} (train {len(train)}, held-out test {len(test)}, split by star)")
    print("verdicts:", counts)
    print("all completions pass NIMESHA guardrails: yes (rows failing were dropped)")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_KOI_PATH)
