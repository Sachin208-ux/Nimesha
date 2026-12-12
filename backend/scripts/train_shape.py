"""Train Viveka's light-curve SHAPE model on the AstroNet dataset (Kepler DR24 TCEs).

AstroNet provides each signal as two folded light-curve views (global: 2001 bins, local: 201
bins). Instead of a CNN, a gradient-boosted model learns the transit SHAPE from the binned
views: fast on a laptop CPU, no TensorFlow/GPU needed. Split BY STAR (kepid), no leakage.
Labels: PC = planet candidate (1); AFP + NTP = not planet (0); UNK dropped.
"""

import glob
import json
import sys
from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import GroupShuffleSplit
from tfrecord.reader import tfrecord_loader

BACKEND = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND / "data" / "raw" / "astronet"
MODEL_PATH = BACKEND / "models" / "viveka_shape.joblib"
METRICS_PATH = BACKEND / "data" / "pramana" / "shape_model.json"
SEED = 42
GLOBAL_BINS = 201  # global view (2001) re-binned to keep the model small and fast
SCALARS = ["tce_period", "tce_duration", "tce_depth", "tce_impact", "tce_model_snr", "tce_prad"]


def rebin(view: np.ndarray, n: int) -> np.ndarray:
    edges = np.linspace(0, len(view), n + 1).astype(int)
    return np.array(
        [view[a:b].mean() for a, b in zip(edges[:-1], edges[1:], strict=True)]
    )


def load(data_dir: Path):
    files = sorted(glob.glob(str(data_dir / "*")))
    if not files:
        raise SystemExit(f"No AstroNet files found in {data_dir}")
    X_shape, X_scalar, y, stars = [], [], [], []
    for path in files:
        for r in tfrecord_loader(path, None):
            label = r["av_training_set"]
            label = label.decode() if isinstance(label, bytes) else str(label)
            if label not in ("PC", "AFP", "NTP"):
                continue
            g = rebin(np.asarray(r["global_view"], dtype=float), GLOBAL_BINS)
            loc = np.asarray(r["local_view"], dtype=float)
            X_shape.append(np.concatenate([loc, g]))
            X_scalar.append([float(r[k][0]) for k in SCALARS])
            y.append(1 if label == "PC" else 0)
            stars.append(int(r["kepid"][0]))
    return np.array(X_shape), np.array(X_scalar), np.array(y), np.array(stars)


def scalar_features(s: np.ndarray) -> np.ndarray:
    period, duration, depth, impact, snr, prad = s.T
    return np.column_stack(
        [
            np.log10(period),
            duration,
            np.log10(np.clip(depth, 1, None)),
            impact,
            np.log10(np.clip(snr, 1, None)),
            prad,
        ]
    )


def model():
    return lgb.LGBMClassifier(
        n_estimators=500,
        learning_rate=0.03,
        num_leaves=31,
        min_child_samples=20,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.5,
        random_state=SEED,
        verbose=-1,
    )


def ece(y, p, bins=10):
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    return float(
        sum(
            (idx == b).mean() * abs(p[idx == b].mean() - y[idx == b].mean())
            for b in range(bins)
            if (idx == b).any()
        )
    )


def main(data_dir: Path):
    X_shape, X_scalar_raw, y, stars = load(data_dir)
    X_scalar = scalar_features(X_scalar_raw)
    X_both = np.hstack([X_shape, X_scalar])

    outer = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEED)
    trval, test = next(outer.split(X_shape, y, stars))
    inner = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=SEED)
    tr_i, cal_i = next(inner.split(X_shape[trval], y[trval], stars[trval]))
    train, calib = trval[tr_i], trval[cal_i]
    assert not set(stars[train]) & set(stars[test]), "star leakage!"

    results = {
        "dataset": "AstroNet (Kepler DR24 TCEs): PC vs AFP+NTP, split by star",
        "n_train": int(len(train)),
        "n_calibration": int(len(calib)),
        "n_test": int(len(test)),
        "test_positive_rate": float(y[test].mean()),
    }

    # Ablation on the SAME split: scalars only vs light-curve shape only vs both
    ablation = {}
    for name, X in [
        ("scalar features only", X_scalar),
        ("light-curve shape only", X_shape),
        ("shape + scalars (fused)", X_both),
    ]:
        m = model().fit(X[train], y[train])
        p = m.predict_proba(X[test])[:, 1]
        ablation[name] = {
            "pr_auc": float(average_precision_score(y[test], p)),
            "roc_auc": float(roc_auc_score(y[test], p)),
        }
    results["ablation"] = ablation

    # Final shape model, calibrated on the calibration split
    shape = model().fit(X_shape[train], y[train])
    iso = IsotonicRegression(out_of_bounds="clip").fit(
        shape.predict_proba(X_shape[calib])[:, 1], y[calib]
    )
    raw = shape.predict_proba(X_shape[test])[:, 1]
    cal = iso.predict(raw)
    results.update(
        {
            "shape_model_pr_auc": float(average_precision_score(y[test], cal)),
            "shape_model_roc_auc": float(roc_auc_score(y[test], cal)),
            "brier": float(brier_score_loss(y[test], cal)),
            "ece_before_calibration": ece(y[test], raw),
            "ece_after_calibration": ece(y[test], cal),
        }
    )

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {"model": shape, "calibrator": iso, "local_bins": 201, "global_bins": GLOBAL_BINS},
        MODEL_PATH,
    )
    METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    METRICS_PATH.write_text(json.dumps(results, indent=2))

    print(f"Signals: train {len(train)} / calib {len(calib)} / test {len(test)} (split by star)")
    for name, m in ablation.items():
        print(f"  {name:<26} PR-AUC {m['pr_auc']:.3f} | ROC-AUC {m['roc_auc']:.3f}")
    print(
        f"Calibrated shape model: PR-AUC {results['shape_model_pr_auc']:.3f} | "
        f"ECE {results['ece_before_calibration']:.3f} -> {results['ece_after_calibration']:.3f}"
    )
    print(f"Saved {MODEL_PATH} and {METRICS_PATH}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DATA_DIR)
