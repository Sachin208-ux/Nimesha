"""Train Viveka's LightGBM vetter on the Kepler KOI table, calibrate it, evaluate it honestly,
and test it cross-mission on TESS (Astronet-Triage-v2). Splits are BY STAR (no leakage)."""

import json
import sys
from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import GroupShuffleSplit

BACKEND = Path(__file__).resolve().parents[1]
RAW = BACKEND / "data" / "raw"
MODEL_PATH = BACKEND / "models" / "viveka_lgbm.joblib"
METRICS_PATH = BACKEND / "data" / "pramana" / "classifier.json"
SEED = 42

# Features NIMESHA's own pipeline can also compute for a new star (so the model is usable live).
# koi_score and koi_fpflag_* are NEVER features: they are NASA's own vetting outputs
# (label leakage).
FULL = [
    "log_period",
    "duration_h",
    "log_depth",
    "impact",
    "rp_earth",
    "log_snr",
    "teff",
    "logg",
    "star_radius",
    "duration_ratio",
]
PORTABLE = [
    "log_period",
    "duration_h",
    "log_depth",
    "rp_earth",
    "star_radius",
    "logg",
    "duration_ratio",
]
GROUPS = {
    "transit shape only": ["log_period", "duration_h", "log_depth", "impact", "duration_ratio"],
    "+ stellar": [
        "log_period",
        "duration_h",
        "log_depth",
        "impact",
        "duration_ratio",
        "teff",
        "logg",
        "star_radius",
        "rp_earth",
    ],
    "full (+ SNR)": FULL,
}


def add_features(
    df, period, duration_h, depth_ppm, star_radius, logg, impact=None, snr=None, teff=None
):
    out = pd.DataFrame(index=df.index)
    out["log_period"] = np.log10(period)
    out["duration_h"] = duration_h
    out["log_depth"] = np.log10(depth_ppm.clip(lower=1))
    out["star_radius"] = star_radius
    out["logg"] = logg
    out["rp_earth"] = np.sqrt(depth_ppm.clip(lower=0) / 1e6) * star_radius * 109.2
    mass = 10 ** (logg - 4.438) * star_radius**2
    a_rs = 215.03 * mass ** (1 / 3) * (period / 365.25) ** (2 / 3) / star_radius
    expected_h = period / np.pi * np.arcsin(np.clip(1 / a_rs, 0, 1)) * 24
    out["duration_ratio"] = duration_h / expected_h  # ~1 for planets on circular orbits
    if impact is not None:
        out["impact"] = impact
    if snr is not None:
        out["log_snr"] = np.log10(snr.clip(lower=1))
    if teff is not None:
        out["teff"] = teff
    return out


def load_koi(path):
    koi = pd.read_csv(path, comment="#")
    koi = koi[koi["koi_disposition"].isin(["CONFIRMED", "FALSE POSITIVE", "CANDIDATE"])].copy()
    feats = add_features(
        koi,
        koi["koi_period"],
        koi["koi_duration"],
        koi["koi_depth"],
        koi["koi_srad"],
        koi["koi_slogg"],
        koi["koi_impact"],
        koi["koi_model_snr"],
        koi["koi_steff"],
    )
    feats["label"] = (koi["koi_disposition"] == "CONFIRMED").astype(int)
    feats["disposition"] = koi["koi_disposition"]
    feats["star"] = koi["kepid"]
    feats["reason"] = np.select(
        [
            koi["koi_fpflag_ss"] == 1,
            koi["koi_fpflag_co"] == 1,
            koi["koi_fpflag_nt"] == 1,
            koi["koi_fpflag_ec"] == 1,
        ],
        ["EB", "OTHER", "SPOT/SYS", "OTHER"],
        default="",
    )
    return feats.replace([np.inf, -np.inf], np.nan)


def load_tess(path):
    tess = pd.read_csv(path, comment="#")
    for col in ["Period", "Duration", "Depth", "SMass", "SRad", "SRadEst"]:
        tess[col] = pd.to_numeric(tess[col], errors="coerce")  # drops the units row
    tess = tess[tess["Period"].notna()]
    # Triage labels: E = eclipse-like signal, J = junk, S = stellar variability, N = no signal.
    # (B = background eclipse is ambiguous, so it is left out.)
    tess = tess[tess["Consensus Label"].isin(["E", "J", "S", "N"])].copy()
    srad = tess["SRad"].fillna(tess["SRadEst"])
    mass = tess["SMass"].fillna(1.0)
    logg = 4.438 + np.log10(mass / srad**2)
    feats = add_features(tess, tess["Period"], tess["Duration"] * 24, tess["Depth"], srad, logg)
    feats["label"] = (tess["Consensus Label"] == "E").astype(int)
    return feats.replace([np.inf, -np.inf], np.nan)


def make_model():
    return lgb.LGBMClassifier(
        n_estimators=400,
        learning_rate=0.03,
        num_leaves=31,
        min_child_samples=20,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        random_state=SEED,
        verbose=-1,
    )


def expected_calibration_error(y, p, bins=10):
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    ece, curve = 0.0, []
    for b in range(bins):
        m = idx == b
        if m.any():
            ece += m.mean() * abs(p[m].mean() - y[m].mean())
            curve.append(
                {"predicted": float(p[m].mean()), "observed": float(y[m].mean()), "n": int(m.sum())}
            )
    return float(ece), curve


def pr_curve(y, p, n=50):
    thresholds = np.linspace(0.01, 0.99, n)
    pts = []
    for t in thresholds:
        pred = p >= t
        tp = int((pred & (y == 1)).sum())
        precision = tp / pred.sum() if pred.sum() else 1.0
        recall = tp / (y == 1).sum()
        pts.append({"threshold": float(t), "precision": float(precision), "recall": float(recall)})
    return pts


def main(koi_path, tess_path=None):
    data = load_koi(koi_path)
    labelled = data[data["disposition"] != "CANDIDATE"]

    # Split BY STAR: 60% train, 20% calibration, 20% test
    outer = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEED)
    trainval_idx, test_idx = next(outer.split(labelled, groups=labelled["star"]))
    trainval, test = labelled.iloc[trainval_idx], labelled.iloc[test_idx]
    inner = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=SEED)
    tr_idx, cal_idx = next(inner.split(trainval, groups=trainval["star"]))
    train, calib = trainval.iloc[tr_idx], trainval.iloc[cal_idx]
    assert not set(train["star"]) & set(test["star"]), "star leakage!"

    model = make_model().fit(train[FULL], train["label"])
    iso = IsotonicRegression(out_of_bounds="clip").fit(
        model.predict_proba(calib[FULL])[:, 1], calib["label"]
    )
    raw = model.predict_proba(test[FULL])[:, 1]
    cal = iso.predict(raw)
    y = test["label"].to_numpy()

    ece_raw, _ = expected_calibration_error(y, raw)
    ece_cal, reliability = expected_calibration_error(y, cal)
    results = {
        "dataset": "Kepler KOI cumulative (CONFIRMED vs FALSE POSITIVE), split by star",
        "n_train": int(len(train)),
        "n_calibration": int(len(calib)),
        "n_test": int(len(test)),
        "test_positive_rate": float(y.mean()),
        "features": FULL,
        "pr_auc": float(average_precision_score(y, cal)),
        "roc_auc": float(roc_auc_score(y, cal)),
        "brier": float(brier_score_loss(y, cal)),
        "ece_before_calibration": ece_raw,
        "ece_after_calibration": ece_cal,
        "reliability": reliability,
        "pr_curve": pr_curve(y, cal),
    }

    # False positives caught, by NASA's reason flag (test set, threshold 0.5)
    fp = test[test["label"] == 0].copy()
    fp["caught"] = cal[test["label"].to_numpy() == 0] < 0.5
    results["false_positives_caught_by_reason"] = {
        r: {"n": int(len(g)), "caught": float(g["caught"].mean())}
        for r, g in fp[fp["reason"] != ""].groupby("reason")
    }

    # Ablation: same split, different feature groups
    ablation = {}
    for name, cols in GROUPS.items():
        m = make_model().fit(train[cols], train["label"])
        ablation[name] = float(average_precision_score(y, m.predict_proba(test[cols])[:, 1]))
    results["ablation_pr_auc"] = ablation

    # Cross-mission: portable model trained on Kepler, tested on TESS (planet vs eclipsing binary)
    if tess_path:
        tess = load_tess(tess_path)
        portable = make_model().fit(trainval[PORTABLE], trainval["label"])
        p = portable.predict_proba(tess[PORTABLE])[:, 1]
        results["cross_mission_tess"] = {
            "dataset": "Astronet-Triage-v2 (TESS): eclipse-like (E) vs junk/variability (J,S,N)",
            "n": int(len(tess)),
            "positive_rate": float(tess["label"].mean()),
            "features": PORTABLE,
            "pr_auc": float(average_precision_score(tess["label"], p)),
            "roc_auc": float(roc_auc_score(tess["label"], p)),
        }

    # Final model: train on train+calib split's train part, keep calibrator from calib set
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "calibrator": iso, "features": FULL}, MODEL_PATH)
    METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    METRICS_PATH.write_text(json.dumps(results, indent=2))

    print(
        f"Train/calib/test (by star): {results['n_train']}/"
        f"{results['n_calibration']}/{results['n_test']}"
    )
    print(
        f"PR-AUC {results['pr_auc']:.3f} | ROC-AUC {results['roc_auc']:.3f} | "
        f"Brier {results['brier']:.3f}"
    )
    print(f"Calibration error (ECE): {ece_raw:.3f} before -> {ece_cal:.3f} after isotonic")
    print("Ablation PR-AUC:", {k: round(v, 3) for k, v in ablation.items()})
    print("False positives caught by reason:", results["false_positives_caught_by_reason"])
    if "cross_mission_tess" in results:
        t = results["cross_mission_tess"]
        print(
            f"Cross-mission TESS (n={t['n']}): PR-AUC {t['pr_auc']:.3f} | "
            f"ROC-AUC {t['roc_auc']:.3f} "
            f"(positive rate {t['positive_rate']:.2f})"
        )
    print(f"Saved model -> {MODEL_PATH}\nSaved metrics -> {METRICS_PATH}")


if __name__ == "__main__":
    koi = sys.argv[1] if len(sys.argv) > 1 else str(RAW / "koi_cumulative.csv")
    tess = sys.argv[2] if len(sys.argv) > 2 else str(RAW / "triage_v2_labels.csv")
    main(koi, tess if Path(tess).exists() else None)
