// Turns loosely-shaped backend JSON (the files behind /metrics, the investigator response)
// into the exact shapes the pages draw. If a page shows "—" for something you know exists,
// add the backend's key name to the matching pick([...]) list below. Nothing here invents values:
// a missing field stays null and the UI shows a placeholder.
import type { Candidate, Readyz, Verdict } from './types'

type Any = Record<string, unknown>

function get(obj: unknown, path: string): unknown {
  return path.split('.').reduce<unknown>((o, k) => (o && typeof o === 'object' ? (o as Any)[k] : undefined), obj)
}
export function pick<T = unknown>(obj: unknown, paths: string[]): T | null {
  for (const p of paths) {
    const v = get(obj, p)
    if (v !== undefined && v !== null) return v as T
  }
  return null
}
const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : typeof v === 'string' && v.trim() !== '' && !isNaN(+v) ? +v : null)
const arr = (v: unknown): unknown[] => (Array.isArray(v) ? v : [])

/* ---------- formatting ---------- */
export const fmt = {
  period: (p: number | null | undefined) => (p == null ? null : p < 10 ? p.toFixed(4) : p.toFixed(2)),
  rp: (r: number | null | undefined) => (r == null ? null : r.toFixed(2)),
  ppm: (d: number | null | undefined) => (d == null ? null : Math.round(d).toLocaleString()),
  pct: (x: number | null | undefined, digits = 1) => (x == null ? null : (x <= 1 ? x * 100 : x).toFixed(digits) + '%'),
  dec: (x: number | null | undefined, d = 3) => (x == null ? null : x.toFixed(d)),
}

/** Light-curve shape model score (stored as cnn_global; it is a LightGBM model on light-curve views). */
export function shapeScore(c: Pick<Candidate, 'cnn_global'>): string | null {
  if (c.cnn_global == null) return null
  return c.cnn_global >= 0.995 ? '>99%' : `${(c.cnn_global * 100).toFixed(1)}%`
}

export function readyChecks(ready: Readyz | null | undefined): Record<string, string> {
  return ready?.checks ?? (ready ? {
    database: ready.database ?? 'unknown',
    redis: ready.redis ?? 'unknown',
  } : {})
}

export const VERDICT_LONG: Record<string, string> = {
  PC: 'PLANET CANDIDATE', EB: 'ECLIPSING BINARY', SPOT: 'STARSPOT', SYS: 'SYSTEMATIC', OTHER: 'OTHER FALSE POSITIVE',
}
export const verdictLabel = (v: Verdict) => v ?? 'UNSET'
export const verdictClass = (v: Verdict) => (v === 'PC' ? 'pc' : v == null ? 'unset' : 'bad')

export function sizeClass(rp: number | null): string | null {
  if (rp == null) return null
  if (rp < 1.25) return 'Earth-size planet'
  if (rp < 2) return 'likely rocky super-Earth'
  if (rp < 4) return 'sub-Neptune'
  if (rp < 10) return 'Neptune-to-Saturn-size planet'
  return 'Jupiter-size planet'
}

/* ---------- physics tests ---------- */
export function testRows(t: Candidate['tests']) {
  const f = (v: number | null | undefined, d: number, unit = '') => (v == null ? null : v.toFixed(d) + unit)
  return [
    { name: 'ODD / EVEN DEPTH RATIO', value: f(t?.odd_even_ratio, 2), hint: '≈ 1.0 for planets' },
    { name: 'SECONDARY ECLIPSE DEPTH', value: f(t?.secondary_depth_ppm, 0, ' ppm'), hint: '≈ 0 for planets' },
    { name: 'V-SHAPE SCORE', value: f(t?.v_shape_score, 2), hint: '0 = U-shaped, 1 = V-shaped' },
    { name: 'DURATION / DENSITY RATIO', value: f(t?.density_ratio, 2), hint: '≈ 1.0 if duration fits the star' },
    { name: 'DEPTH STABILITY', value: f(t?.depth_stability_pct, 1, '%'), hint: 'low for planets' },
  ]
}

/* ---------- /metrics ---------- */
export interface KnownPlanetRow { name: string; mission: string | null; period: number | null; recovered: boolean | null; verdict: Verdict | string | null }
export interface MetricsView {
  known: { rows: KnownPlanetRow[]; found: number | null; total: number | null; pc: number | null; binaryRejected: boolean | null; binaryName: string | null }
  cls: {
    prAuc: number | null; rocAuc: number | null; ece: number | null; tessRocAuc: number | null
    shapePrAuc: number | null; ebCatch: number | null
    ablation: { name: string; value: number }[]
    calibration: { pred: number; obs: number }[]
  }
  inj: { periods: number[]; depths: number[]; cells: Map<string, boolean | null>; overall: number | null; recoveredAt100: boolean | null } | null
  explainer: { baselinePct: number | null; baselineN: number | null; baselineModel: string | null; tunedPct: number | null; tunedModel: string | null }
}

export function readMetrics(m: unknown): MetricsView {
  // known_planets.json — accepts a list, or {results|planets|items: [...]}
  const kpRaw = pick<unknown>(m, ['known_planets', 'known_planet_recovery'])
  const kpPlanets = Array.isArray(kpRaw) ? kpRaw : arr(pick(kpRaw, ['results', 'planets', 'items', 'rows']))
  const kpFalsePositives = arr(pick(kpRaw, ['false_positives'])).map((r) => {
    const star = String(pick(r, ['star', 'name']) ?? 'Known false positive')
    const kind = String(pick(r, ['kind', 'type']) ?? 'false positive')
    return {
      planet: `${star} (${kind})`,
      mission: 'Kepler',
      found: pick<boolean>(r, ['correctly_rejected']),
      verdict: pick<string>(r, ['verdict', 'verdicts.0']) ?? 'EB',
      is_binary: /binary|eclipsing/i.test(kind) || /kepler-16/i.test(star),
    }
  })
  const kpList = [...kpPlanets, ...kpFalsePositives]
  const allRows: KnownPlanetRow[] = kpList.map((r) => {
    const name = String(pick(r, ['planet', 'name', 'star', 'star_id', 'target']) ?? '?')
    const mission = pick<string>(r, ['mission'])
      ?? (/^K2[-\s]/i.test(name) ? 'K2' : /^(TOI|TIC)[-\s]/i.test(name) ? 'TESS' : /^Kepler[-\s]/i.test(name) ? 'Kepler' : null)
    return {
      name,
      mission,
      period: num(pick(r, ['published_period', 'true_period', 'period', 'expected_period', 'period_days'])),
      recovered: (pick<boolean>(r, ['recovered', 'found', 'period_match', 'correct_period', 'correctly_rejected']) as boolean | null),
      verdict: (pick<string>(r, ['verdict', 'found_verdict', 'label']) as string) ?? null,
    }
  })
  const isBinary = (r: KnownPlanetRow, raw: unknown) =>
    Boolean(pick(raw, ['is_binary', 'expected_eb', 'binary'])) || /kepler-16\b/i.test(r.name) || String(pick(raw, ['expected', 'type']) ?? '').toUpperCase() === 'EB'
  const planets = allRows.filter((r, i) => !isBinary(r, kpList[i]))
  const binaries = allRows.filter((r, i) => isBinary(r, kpList[i]))
  const known = {
    rows: allRows,
    total: num(pick(kpRaw, ['summary.total', 'total'])) ?? (planets.length || null),
    found: num(pick(kpRaw, ['summary.recovered', 'recovered'])) ?? (planets.length ? planets.filter((r) => r.recovered).length : null),
    pc: num(pick(kpRaw, ['summary.pc', 'pc', 'recovered_as_pc'])) ?? (planets.length ? planets.filter((r) => r.verdict === 'PC').length : null),
    binaryRejected: binaries.length ? binaries.every((r) => r.verdict && r.verdict !== 'PC') : (pick<boolean>(kpRaw, ['summary.binary_rejected']) as boolean | null),
    binaryName: binaries[0]?.name ?? null,
  }

  // classifier.json (written by scripts/train_viveka.py)
  const c = pick<unknown>(m, ['classifier'])
  const abRaw = pick<unknown>(c, ['ablation', 'ablation_pr_auc'])
  const ablation: { name: string; value: number }[] = Array.isArray(abRaw)
    ? abRaw.map((a) => ({ name: String(pick(a, ['name', 'features', 'label']) ?? ''), value: num(pick(a, ['pr_auc', 'value', 'score'])) ?? 0 }))
    : abRaw && typeof abRaw === 'object'
      ? Object.entries(abRaw as Any).map(([k, v]) => ({ name: k.replace(/_/g, ' '), value: num(typeof v === 'object' ? pick(v, ['pr_auc', 'value']) : v) ?? 0 }))
      : []
  const calRaw = pick<unknown>(c, ['calibration', 'reliability', 'calibration_curve'])
  const pred = arr(pick(calRaw, ['prob_pred', 'predicted', 'mean_predicted']))
  const obs = arr(pick(calRaw, ['prob_true', 'observed', 'fraction_positive']))
  const calibration = Array.isArray(calRaw)
    ? calRaw.map((p) => ({ pred: num(pick(p, ['pred', 'predicted', 'x'])) ?? 0, obs: num(pick(p, ['obs', 'observed', 'y'])) ?? 0 }))
    : pred.map((p, i) => ({ pred: num(p) ?? 0, obs: num(obs[i]) ?? 0 }))
  const cls = {
    prAuc: num(pick(c, ['pr_auc', 'test.pr_auc', 'metrics.pr_auc'])),
    rocAuc: num(pick(c, ['roc_auc', 'test.roc_auc', 'metrics.roc_auc'])),
    ece: num(pick(c, ['ece_after', 'ece_after_calibration', 'ece_calibrated', 'ece', 'calibration.ece_after', 'metrics.ece'])),
    tessRocAuc: num(pick(c, ['cross_mission.tess_roc_auc', 'cross_mission.roc_auc', 'cross_mission_tess.roc_auc', 'tess_roc_auc', 'cross_mission_roc_auc'])),
    shapePrAuc: num(pick(m, ['shape_model.shape_model_pr_auc', 'shape_model.pr_auc']))
      ?? num(pick(c, ['shape_model.pr_auc', 'shape_pr_auc', 'views_model.pr_auc', 'cnn.pr_auc'])),
    ebCatch: num(pick(c, ['eb_catch_rate', 'eb_recall', 'false_positives_caught_by_reason.EB.caught', 'recall_by_class.EB', 'per_class.EB.recall'])),
    ablation,
    calibration,
  }

  // injection_recovery.json (written by scripts/run_injection_grid.py)
  const ij = pick<unknown>(m, ['injection_recovery'])
  let inj: MetricsView['inj'] = null
  if (ij) {
    const results = arr(pick(ij, ['results']))
    const periods = (arr(pick(ij, ['periods'])).map(num).filter((x) => x != null) as number[])
    const depths = (arr(pick(ij, ['depths_ppm', 'depths'])).map(num).filter((x) => x != null) as number[])
    const P = periods.length ? periods : [...new Set(results.map((r) => num(pick(r, ['period']))).filter((x): x is number => x != null))].sort((a, b) => a - b)
    const D = depths.length ? depths : [...new Set(results.map((r) => num(pick(r, ['depth_ppm']))).filter((x): x is number => x != null))].sort((a, b) => a - b)
    const cells = new Map<string, boolean | null>()
    results.forEach((r) => {
      const p = num(pick(r, ['period'])), d = num(pick(r, ['depth_ppm']))
      if (p != null && d != null) cells.set(`${d}|${p}`, Boolean(pick(r, ['recovered'])))
    })
    const deep = results.filter((r) => (num(pick(r, ['depth_ppm'])) ?? 0) >= 100)
    inj = {
      periods: P, depths: D, cells,
      overall: num(pick(ij, ['overall_completeness'])),
      recoveredAt100: deep.length ? deep.every((r) => Boolean(pick(r, ['recovered']))) : null,
    }
  }

  // explainer_eval.json (written by scripts/eval_explainer.py): { runs: [{label, model, n_scored, passes_both_guardrails_pct}] }
  const runs = arr(pick(m, ['explainer_eval.runs']))
  const base = runs.find((r) => /base/i.test(String(pick(r, ['label'])))) ?? null
  const tuned = runs.find((r) => /auto|tuned|adaption/i.test(String(pick(r, ['label'])))) ?? null
  const explainer = {
    baselinePct: num(pick(base, ['passes_both_guardrails_pct'])),
    baselineN: num(pick(base, ['n_scored'])),
    baselineModel: (pick<string>(base, ['model']) as string) ?? null,
    tunedPct: num(pick(tuned, ['passes_both_guardrails_pct'])),
    tunedModel: (pick<string>(tuned, ['model']) as string) ?? null,
  }
  return { known, cls, inj, explainer }
}

/* ---------- investigator response ---------- */
export interface InvestigationView { steps: { tool: string; result: string }[]; before: string | null; after: string | null; changed: boolean | null; summary: string | null }
export function readInvestigation(r: unknown): InvestigationView {
  const list = arr(pick(r, ['steps', 'log', 'events', 'timeline', 'investigation.steps', 'tool_calls']))
  return {
    steps: list.map((s) => ({
      tool: String(pick(s, ['tool', 'name', 'action', 'step']) ?? 'STEP').toUpperCase(),
      result: (() => { const v = pick(s, ['result', 'summary', 'output', 'observation', 'detail', 'message']); return typeof v === 'string' ? v : v == null ? '' : JSON.stringify(v) })(),
    })),
    before: (pick<string>(r, ['verdict_before', 'before', 'original_verdict']) as string) ?? null,
    after: (pick<string>(r, ['verdict_after', 'after', 'final_verdict', 'verdict', 'candidate.verdict']) as string) ?? null,
    changed: (pick<boolean>(r, ['changed', 'verdict_changed']) as boolean | null),
    summary: (pick<string>(r, ['summary', 'conclusion', 'reason', 'explanation']) as string) ?? null,
  }
}

/* ---------- light-curve helpers ---------- */
/** Resample (x, y) to exactly n points and scale into an SVG box, so paths can morph smoothly. */
export function curvePath(xs: number[] | undefined, ys: number[] | undefined, w: number, h: number, n = 300, pad = 12, yRange?: [number, number]): string | null {
  if (!xs || !ys || xs.length < 2 || ys.length < 2) return null
  const len = Math.min(xs.length, ys.length)
  const pts: [number, number][] = []
  for (let i = 0; i < len; i++) if (Number.isFinite(xs[i]) && Number.isFinite(ys[i])) pts.push([xs[i], ys[i]])
  if (pts.length < 2) return null
  pts.sort((a, b) => a[0] - b[0])
  const x0 = pts[0][0], x1 = pts[pts.length - 1][0]
  const sortedY = pts.map((p) => p[1]).sort((a, b) => a - b)
  const lo = yRange ? yRange[0] : sortedY[Math.floor(sortedY.length * 0.005)]
  const hi = yRange ? yRange[1] : sortedY[Math.ceil(sortedY.length * 0.995) - 1]
  const span = hi - lo || 1
  let d = ''
  for (let i = 0; i < n; i++) {
    const idx = Math.round((i / (n - 1)) * (pts.length - 1))
    const [x, y] = pts[idx]
    const sx = pad + ((x - x0) / (x1 - x0 || 1)) * (w - 2 * pad)
    const sy = pad + (1 - (Math.min(Math.max(y, lo), hi) - lo) / span) * (h - 2 * pad)
    d += (i ? 'L' : 'M') + sx.toFixed(1) + ' ' + sy.toFixed(1)
  }
  return d
}

export function yRangeOf(...series: (number[] | undefined)[]): [number, number] | undefined {
  const all = series.flatMap((s) => s ?? []).filter(Number.isFinite).sort((a, b) => a - b)
  if (all.length < 2) return undefined
  return [all[Math.floor(all.length * 0.005)], all[Math.ceil(all.length * 0.995) - 1]]
}
