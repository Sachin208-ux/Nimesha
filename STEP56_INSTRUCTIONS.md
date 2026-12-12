# Step 56: Viveka ML (LightGBM) - instructions for the coding agent

Unzip this archive into the repository root (the folder that contains `backend/`).
It adds these files (do NOT invent or rewrite them):

- `backend/scripts/train_viveka.py`      training script (already tested on these exact CSVs)
- `backend/pipeline/viveka/ml.py`        live inference + physics/ML fusion
- `backend/data/raw/koi_cumulative.csv`  Kepler KOI cumulative table (NASA Exoplanet Archive)
- `backend/data/raw/triage_v2_labels.csv` Astronet-Triage-v2 TESS labels (Zenodo)

## 1. Setup (run in backend/, venv active)
```
uv add lightgbm scikit-learn
```
Add this line to `backend/.gitignore`:
```
data/raw/
```

## 2. Train
```
python -m scripts.train_viveka
```
Expected (reference run on these files; small differences are fine):
- Train/calib/test (by star): 4519/1522/1546
- PR-AUC ~0.958 | ROC-AUC ~0.981 | Brier ~0.048
- ECE ~0.018 before -> ~0.016 after isotonic
- Ablation PR-AUC: shape only ~0.90, + stellar ~0.94, full ~0.965
- Cross-mission TESS ROC-AUC ~0.39 (expected: Kepler model does not transfer; honest result)
Outputs: `backend/models/viveka_lgbm.joblib`, `backend/data/pramana/classifier.json`

## 3. Wire the model into `backend/pipeline/orchestrator.py`
(a) Add the import:
```python
from pipeline.viveka.ml import build_features, fuse, ml_probability
```
(b) Find the "same-period" loop (it checks `abs(previous.period_days - fit.period) / previous.period_days < 0.01`
and ends with `break`). DIRECTLY AFTER that loop, add:
```python
            # Viveka part 2: calibrated ML probability, fused with the physics verdict
            impact = float(fit.a_rs * np.cos(np.radians(fit.inc)))
            ml_prob = ml_probability(build_features(
                period=fit.period, duration_hours=fit.duration_hours, depth_ppm=fit.depth_ppm,
                impact=impact, snr=signal.snr, star_radius=star.radius,
                star_mass=star.mass, star_teff=star.teff,
            ))
            final_confidence = fuse(physics.verdict, physics.confidence, ml_prob)
            tests = {
                **physics.tests_dict(),
                "physics_confidence": physics.confidence,
                "ml_probability": ml_prob,
            }
```
(c) In the `CandidateResult(...)` call AND the `template_explanation(...)` call inside it:
- replace every `tests=physics.tests_dict()` with `tests=tests`
- replace every `confidence=physics.confidence` with `confidence=final_confidence`

(d) In `emit("candidate_found", ...)` change `confidence=physics.confidence` to `confidence=final_confidence`.

## 4. Verify
```
pytest -v
python -m scripts.try_pipeline Kepler-10 Kepler     # expect both planets PC, high confidence
python -m scripts.try_pipeline Kepler-16 Kepler     # expect EB, low confidence
```
Restart uvicorn and open http://localhost:8010/api/v1/metrics -> the "classifier" section must be filled.

## 5. Commit
```
git add .
git commit -m "feat(viveka): LightGBM vetter (split by star), isotonic calibration, physics+ML fusion; pramana ML metrics"
```
