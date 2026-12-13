// Mirrors backend/app/schemas/*.py. If the backend changes a field, change it here.

export type Mission = 'Kepler' | 'K2' | 'TESS'
// The backend enum has PC / EB / SPOT / SYS; OTHER is accepted too. null = never vetted (old rows).
export type Verdict = 'PC' | 'EB' | 'SPOT' | 'SYS' | 'OTHER' | null
export type ReviewStatus = 'pending' | 'accepted' | 'rejected'

export interface PhysicsTests {
  odd_even_ratio?: number | null
  secondary_depth_ppm?: number | null
  v_shape_score?: number | null
  density_ratio?: number | null
  depth_stability_pct?: number | null
}

export interface PlotData {
  raw_time: number[]
  raw_flux: number[]
  clean_time: number[]
  clean_flux: number[]
  fold_phase: number[]
  fold_flux: number[]
  model_phase: number[]
  model_flux: number[]
}

export interface Candidate {
  id: string
  run_id: string
  star_id: string
  mission: Mission
  period_days: number
  t0: number
  depth_ppm: number | null
  duration_hours: number | null
  rp_earth: number | null
  snr: number | null
  sde: number | null
  confidence: number | null
  verdict: Verdict
  tests: PhysicsTests
  cnn_global: number | null
  cnn_local: number | null
  explanation: string | null
  review_status: ReviewStatus
  created_at: string
}

export interface CandidateDetail extends Candidate {
  plots?: PlotData | null
}

export interface CandidatePage {
  items: Candidate[]
  total: number
}

export interface RunOut {
  id: string
  status: 'queued' | 'running' | 'completed' | 'failed'
  mission: Mission
  total_stars: number
  processed_stars: number
  candidates_found: number
  created_at: string
  finished_at: string | null
}

// WebSocket events: { type, ts, ...details }.
// Types seen from the backend: run_started, stage_started, stage_done, log, candidate_found,
// star_done, progress, run_complete, run_failed, error.
export interface RunEvent {
  type: string
  ts?: string
  [key: string]: unknown
}

export interface Readyz {
  status: 'ready' | 'not_ready'
  checks?: Record<string, string>
  database?: string
  redis?: string
}

// /metrics is assembled from JSON files in data/pramana/. Everything is optional on purpose:
// a missing file must not break the page.
export interface Metrics {
  known_planets?: unknown
  injection_recovery?: unknown
  classifier?: unknown
  explainer_eval?: unknown
  [key: string]: unknown
}
