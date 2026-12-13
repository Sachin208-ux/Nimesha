# NIMESHA: Physics-Aware AI for Exoplanet Transit Discovery

**Team VYOMNETRA · Starforge @ BMSITM · Problem SW-3: Exoplanet Signal Hunter**

NIMESHA searches NASA Kepler, K2, and TESS light curves for exoplanet transits, validates its cleaning with injection-recovery tests, explains false-positive signals, and assigns candidate confidence using physics tests and a calibrated ML model.

## Results

| Test | Result |
|---|---|
| Published planets recovered at the correct period | **9 / 9**, all classified as planet candidates |
| Known eclipsing binary (Kepler-16) | Correctly rejected with reasons |
| Held-out Kepler stars (split by star) | PR-AUC **0.958**, ROC-AUC **0.981** |
| Calibration error after isotonic calibration | ECE **0.016** |
| Eclipsing-binary false positives caught | **97.7%** |
| Kepler-10 injection grid | 100 ppm injections recovered at all six tested periods (1–30 days); median depth retention **100.4%** |
| Kepler-trained model evaluated on TESS | ROC-AUC **0.39**, highlighting cross-mission transfer limits |
| AstroNet light-curve shape model (split by star) | Shape-only PR-AUC **0.924** vs **0.841** for scalar features; calibrated PR-AUC **0.913**, ECE **0.020 → 0.009** |

The 42-case injection grid had **64.3% overall completeness**; shallower signals were missed in some cases. These sensitivity results are from Kepler-10, not a guarantee for every star. NIMESHA also independently re-detected **K2-236 b**, discovered by PRL Ahmedabad.

## How it works

| Module | Role |
|---|---|
| **Shodhana** (purification) | Upper-only outlier clipping, biweight detrending with a window based on transit duration, and iterative transit masking |
| **Anveshana** (search) | Transit search and refinement, SDE > 7 and SNR > 7.1 detection gate, multi-planet loop |
| **Fitting** | Physical transit-model fitting and host-star parameters to estimate planet radius, depth, and duration |
| **Viveka** (discernment) | Odd/even, secondary-eclipse, grazing-geometry, stellar-density, and depth-stability tests; calibrated LightGBM fusion ("physics can veto, ML ranks") |
| **Pramana** (proof) | Injection-recovery, published-planet benchmark, PR-AUC, calibration, and ablation metrics |
| **Agents** | Evidence-based plain-English explanations; Investigator-planned SIMBAD, Gaia DR3, and NASA Exoplanet Archive checks with fixed rules for verdict updates |

## Tech stack

FastAPI · Pydantic v2 · SQLAlchemy 2 · Alembic · PostgreSQL · Redis pub/sub · Ray · WebSockets · lightkurve · astroquery · wotan · transitleastsquares · batman · LightGBM · scikit-learn · Ollama (optional local LLM) · Docker Compose · pytest · Ruff

## Quick start

Requirements: Docker Desktop for the Docker option, [uv](https://docs.astral.sh/uv/) for local development, and optionally Ollama for LLM-assisted agents.

**One command (Docker):**

```bash
git clone https://github.com/Sachin208-ux/Nimesha.git
cd Nimesha
cp backend/.env.example backend/.env
docker compose up -d --build
```

In Windows PowerShell, replace the `cp` command with `Copy-Item backend\.env.example backend\.env`. Then open **http://localhost:8010/docs**.

## Run the frontend

```powershell
cd frontend
npm ci
npm run build
npm run preview
```

Open **http://127.0.0.1:4173**. The frontend calls the API at `/api/v1`; Vite proxies REST and
WebSocket requests to **http://localhost:8010**. Start the Docker API first. For hot reload during
development, use `npm run dev` instead (http://localhost:5173).

**Local development:**

```powershell
git clone https://github.com/Sachin208-ux/Nimesha.git
cd Nimesha
docker compose up -d
cd backend
uv sync
Copy-Item .env.example .env
uv run alembic upgrade head
uv run python -m scripts.run_server
```

The API is available at **http://localhost:8010/docs**.

Optional:

```powershell
ollama pull qwen2.5:3b
uv run python -m scripts.train_viveka
uv run python -m scripts.train_shape
```

Training requires `data/raw/koi_cumulative.csv` and `data/raw/triage_v2_labels.csv` for Viveka, or the AstroNet shards in `data/raw/astronet/` for the shape model. Raw datasets are not included in the repository.

## Try it

```powershell
$env:NIMESHA_API = "http://localhost:8010"
uv run python -m scripts.watch_run Kepler Kepler-10
uv run python -m scripts.run_known_planets
uv run pytest -v
```

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/healthz` | Liveness check |
| GET | `/api/v1/readyz` | Database and Redis readiness |
| POST | `/api/v1/runs` | Start a search over one or more stars |
| WS | `/api/v1/ws/runs/{id}` | Stream live pipeline events |
| GET | `/api/v1/candidates` | List and rank candidates; filter by verdict or run |
| GET | `/api/v1/candidates/export?format=csv\|json` | Download all candidates |
| GET | `/api/v1/candidates/{id}` | Candidate details and plot data |
| POST | `/api/v1/candidates/{id}/investigate` | Run catalogue checks and apply the fixed-rule assessment |
| POST | `/api/v1/candidates/{id}/review` | Human accept/reject review |
| GET | `/api/v1/metrics` | Pramana validation results |

## Data sources

NASA MAST (Kepler, K2, and TESS light curves) · NASA Exoplanet Archive (KOI cumulative table) · TESS Input Catalog · ESA Gaia DR3 · SIMBAD · AstroNet-Triage-v2 (Zenodo).

## Design principles

- Physics tests and calibrated ML score candidates; agents gather evidence and explain. An LLM does not independently change a verdict.
- Split training and test data by star, not by signal, to prevent star-level leakage.
- NASA's vetting outputs are excluded from ML features to prevent label leakage.
- Catalogue failures, LLM downtime, and missing email settings should not prevent a pipeline run.

## Roadmap

Dual-view CNN on the AstroNet dataset · PDF reports · GitHub Actions CI.
