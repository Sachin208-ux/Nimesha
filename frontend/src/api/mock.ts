// Demo-only data, used when VITE_USE_MOCK=true (e.g. if the backend is down on stage).
// Only values from real NIMESHA runs are filled in; unknown values stay null and render as
// placeholders. The UI shows a "DEMO DATA" banner whenever this file is in use.
import type { Candidate, CandidateDetail, CandidatePage, Metrics, Mission, Readyz, RunOut } from './types'

const wait = <T,>(v: T, ms = 250) => new Promise<T>((r) => setTimeout(() => r(v), ms))

function base(id: string, star: string, mission: Mission, period: number, extra: Partial<Candidate> = {}): Candidate {
  return {
    id, run_id: 'demo-run', star_id: star, mission, period_days: period, t0: 0,
    depth_ppm: null, duration_hours: null, rp_earth: null, snr: null, sde: null,
    confidence: null, verdict: 'PC', tests: {}, cnn_global: null, cnn_local: null,
    explanation: null, review_status: 'pending', created_at: new Date().toISOString(), ...extra,
  }
}

const candidates: Candidate[] = [
  base('k10b', 'Kepler-10', 'Kepler', 0.8375, { depth_ppm: 186, rp_earth: 1.47, confidence: 94 }),
  base('k10c', 'Kepler-10', 'Kepler', 45.294, { rp_earth: 2.73 }),
  base('k2-236b', 'K2-236', 'K2', 19.49, { rp_earth: 6.77 }),
  base('k1b', 'Kepler-1', 'Kepler', 2.4706),
  base('k2b', 'Kepler-2', 'Kepler', 2.2047),
  base('k6b', 'Kepler-6', 'Kepler', 3.2347),
  base('k7b', 'Kepler-7', 'Kepler', 4.8855),
  base('k8b', 'Kepler-8', 'Kepler', 3.5225),
  base('toi4603b', 'TOI-4603', 'TESS', 7.246),
  base('k16', 'Kepler-16', 'Kepler', 41.08, { verdict: 'EB' }),
]

function demoPlots() {
  const raw_time: number[] = [], raw_flux: number[] = [], clean_time: number[] = [], clean_flux: number[] = []
  const P = 0.8375, dur = 0.07, depth = 186e-6
  let seed = 7
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647) - 0.5
  for (let i = 0; i < 1500; i++) {
    const t = i * 0.02
    const ph = ((t % P) + P) % P
    const dip = ph < dur ? depth : 0
    const noise = rnd() * 120e-6
    clean_time.push(t); clean_flux.push(1 - dip + noise)
    raw_time.push(t); raw_flux.push(1 - dip + noise + Math.sin(t / 3) * 900e-6 + t * 15e-6)
  }
  const fold_phase: number[] = [], fold_flux: number[] = [], model_phase: number[] = [], model_flux: number[] = []
  for (let i = 0; i < 600; i++) {
    const ph = -0.5 + i / 599
    const inT = Math.abs(ph) < 0.04
    fold_phase.push(ph); fold_flux.push(1 - (inT ? depth : 0) + rnd() * 60e-6)
    model_phase.push(ph); model_flux.push(1 - (inT ? depth : 0))
  }
  return { raw_time, raw_flux, clean_time, clean_flux, fold_phase, fold_flux, model_phase, model_flux }
}

export const mock = {
  healthz: () => wait({ status: 'ok' }),
  readyz: (): Promise<Readyz> => wait({ status: 'ready', checks: { database: 'ok', redis: 'ok' } }, 600),
  metrics: (): Promise<Metrics> => wait({
    known_planets: {
      results: [
        ...['Kepler-10 b|Kepler|0.8375', 'Kepler-10 c|Kepler|45.294', 'Kepler-1 b|Kepler|2.4706', 'Kepler-2 b|Kepler|2.2047',
          'Kepler-6 b|Kepler|3.2347', 'Kepler-7 b|Kepler|4.8855', 'Kepler-8 b|Kepler|3.5225', 'K2-236 b|K2|19.49', 'TOI-4603 b|TESS|7.246']
          .map((s) => { const [planet, mission, p] = s.split('|'); return { planet, mission, published_period: +p, recovered: true, verdict: 'PC' } }),
        { planet: 'Kepler-16 (binary)', mission: 'Kepler', published_period: 41.08, recovered: true, verdict: 'EB', is_binary: true },
      ],
    },
    classifier: {
      pr_auc: 0.958, roc_auc: 0.981, ece_after: 0.016,
      cross_mission: { tess_roc_auc: 0.394 },
      shape_model: { pr_auc: 0.927 }, eb_catch_rate: 0.977,
      ablation: [{ name: 'transit shape only', pr_auc: 0.90 }, { name: '+ stellar properties', pr_auc: 0.94 }, { name: 'full feature set', pr_auc: 0.965 }],
    },
    injection_recovery: {
      overall_completeness: 0.64,
      periods: [1, 2, 4, 8, 16, 30], depths_ppm: [100, 200, 400, 800, 1600],
      results: [100, 200, 400, 800, 1600].flatMap((d) => [1, 2, 4, 8, 16, 30].map((p) => ({ period: p, depth_ppm: d, recovered: true }))),
    },
    explainer_eval: { runs: [{ label: 'base', model: 'qwen2.5:3b', n_scored: 20, passes_both_guardrails_pct: 55 }] },
  }),
  listCandidates: (p: { verdict?: string; run_id?: string }): Promise<CandidatePage> => {
    const items = candidates.filter((c) => (!p.verdict || c.verdict === p.verdict) && (!p.run_id || c.star_id === 'Kepler-10'))
    return wait({ items, total: items.length })
  },
  getCandidate: (id: string): Promise<CandidateDetail> => {
    const c = candidates.find((x) => x.id === id)
    if (!c) return Promise.reject(new Error('Candidate not found'))
    return wait({ ...c, plots: c.id === 'k10b' ? demoPlots() : null })
  },
  review: (id: string, decision: 'accept' | 'reject') => {
    const c = candidates.find((x) => x.id === id)!
    c.review_status = decision === 'accept' ? 'accepted' : 'rejected'
    return wait({ ...c })
  },
  investigate: (_id: string) => wait({ steps: [], summary: 'Demo mode: the Investigator agent needs the live backend (SIMBAD, Gaia, Exoplanet Archive).' }, 1500),
  createRun: (star_ids: string[], mission: Mission): Promise<RunOut> =>
    wait({ id: 'demo-run', status: 'running', mission, total_stars: star_ids.length, processed_stars: 0, candidates_found: 0, created_at: new Date().toISOString(), finished_at: null }),
}
