# NIMESHA · Command Deck (frontend)

React 18 + TypeScript + Vite. HUD "command deck" theme, six pages, wired to the FastAPI backend.

| Route | Page | Backend calls |
|---|---|---|
| `/` | Command Deck (home) | `GET /metrics`, `GET /candidates`, `GET /candidates/{id}`, `GET /readyz` |
| `/mission` | Launch a hunt | `POST /runs`, `WS /ws/runs/{id}`, `GET /candidates?run_id=` , `GET /readyz` |
| `/candidates` | Ranked table | `GET /candidates`, `GET /candidates/{id}`, export links |
| `/drishti/:id` | Candidate review | `GET /candidates/{id}`, `POST /candidates/{id}/investigate`, `POST /candidates/{id}/review` |
| `/drishti` | Empty state | none |
| `/pramana` | Evidence | `GET /metrics` |

The nav badge polls `GET /healthz`. All paths are under `/api/v1`.

## Run it

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173
```

The backend must be running on **port 8010** (`uvicorn app.main:app --port 8010`). Vite forwards
`/api` (REST and WebSocket) to it, so there is no CORS setup. Different port? Change the
`target` in `vite.config.ts`.

**Demo fallback (no backend):** create `.env.local` with `VITE_USE_MOCK=true` and restart `npm run dev`.
A yellow "DEMO DATA MODE" banner shows while it is on. Mock data only contains values from real
runs; unknown values show as placeholders.

## Where to change things

| File | What it does |
|---|---|
| `src/api/types.ts` | TypeScript copies of `backend/app/schemas/*.py`. Change here if a schema changes. |
| `src/api/client.ts` | Every API call. Request bodies: run = `{ star_ids, mission }`, review = `{ decision, note }`. |
| `src/api/adapters.ts` | Reads the JSON files behind `/metrics` and the investigator response. **If a value shows "—" but exists in the backend, add its key name to the matching `pick([...])` list.** Nothing is invented: missing fields stay empty. |
| `src/hooks/useRunSocket.ts` | WebSocket handling. Stage names are matched by keyword (`shodhana`, `search`, `viveka`…); every event is logged even if unknown. |
| `src/pages/*.tsx` | The six pages. |
| `src/styles/hud.css` | Theme: colours, cut-corner panels, animations. |

### Integration checklist

1. **`/metrics` keys.** `readMetrics()` supports the backend's `known_planet_recovery` and
   top-level `shape_model` payloads as well as `known_planets` and classifier-nested legacy keys.
   Open `http://localhost:8010/api/v1/metrics` to compare backend values with the `pick([...])` lists
   in `adapters.ts`. It accepts `ece_after_calibration` and `cross_mission_tess.roc_auc`.
2. **Injection map** is drawn entirely from `injection_recovery.json` (`periods`, `depths_ppm`,
   `results[].recovered`, `overall_completeness`), including the shallow rows that failed.
3. **Shape-model score** on Drishti reads `cnn_global` (it is a LightGBM model on light-curve views;
   the field name is historical). Shows ">99%" when ≥ 0.995.
4. **Verdicts:** filters cover PC / EB / SPOT / SYS / OTHER, plus UNSET for old rows with `verdict = null`.
5. **Investigator:** `readInvestigation()` looks for `steps | log | events | timeline` and
   `verdict_before / verdict_after / changed / summary`. Adjust the key names if your response differs.
6. **Export:** buttons link to `GET /api/v1/candidates/export?format=csv|json`.
7. **System health** reads `/readyz`'s `checks` map or its top-level `database` and `redis` statuses.
8. **Adaption data rating** (A · 9/10) and the tuned model label are constants at the top of
   `src/pages/Pramana.tsx`, because they come from Adaption, not from the backend.

## Build

```bash
npm run build        # outputs dist/
npm run preview
```
