import type { Candidate, CandidateDetail, CandidatePage, Metrics, Mission, Readyz, RunOut, Verdict } from './types'
import { mock } from './mock'

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'
const BASE = (import.meta.env.VITE_API_BASE || '').replace(/\/$/, '') + '/api/v1'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
  })
  if (!res.ok) {
    let detail = ''
    try { detail = JSON.stringify(await res.json()) } catch { /* not JSON */ }
    throw new Error(`${init?.method || 'GET'} ${path} → ${res.status} ${detail}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  useMock: USE_MOCK,

  healthz: () => (USE_MOCK ? mock.healthz() : request<{ status: string }>('/healthz')),
  readyz: () => (USE_MOCK ? mock.readyz() : request<Readyz>('/readyz')),
  metrics: () => (USE_MOCK ? mock.metrics() : request<Metrics>('/metrics')),

  listCandidates: (p: { verdict?: Exclude<Verdict, null>; run_id?: string; limit?: number; offset?: number } = {}) => {
    if (USE_MOCK) return mock.listCandidates(p)
    const q = new URLSearchParams()
    if (p.verdict) q.set('verdict', p.verdict)
    if (p.run_id) q.set('run_id', p.run_id)
    q.set('limit', String(p.limit ?? 200))
    q.set('offset', String(p.offset ?? 0))
    return request<CandidatePage>(`/candidates?${q}`)
  },
  getCandidate: (id: string) => (USE_MOCK ? mock.getCandidate(id) : request<CandidateDetail>(`/candidates/${id}`)),

  review: (id: string, decision: 'accept' | 'reject', note?: string) =>
    USE_MOCK ? mock.review(id, decision) : request<Candidate>(`/candidates/${id}/review`, {
      method: 'POST', body: JSON.stringify({ decision, note: note || null }),
    }),

  // Response shape is read loosely by readInvestigation() in adapters.ts.
  investigate: (id: string) =>
    USE_MOCK ? mock.investigate(id) : request<unknown>(`/candidates/${id}/investigate`, { method: 'POST' }),

  createRun: (star_ids: string[], mission: Mission) =>
    USE_MOCK ? mock.createRun(star_ids, mission) : request<RunOut>('/runs', {
      method: 'POST', body: JSON.stringify({ star_ids, mission }),
    }),

  exportUrl: (format: 'csv' | 'json') => `${BASE}/candidates/export?format=${format}`,

  runSocketUrl: (runId: string) => {
    const base = import.meta.env.VITE_API_BASE
      ? import.meta.env.VITE_API_BASE.replace(/^http/, 'ws').replace(/\/$/, '')
      : `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}`
    return `${base}/api/v1/ws/runs/${runId}`
  },
}
