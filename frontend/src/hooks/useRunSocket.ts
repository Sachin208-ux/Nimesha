import { useEffect, useRef, useState } from 'react'
import { api } from '../api/client'
import type { RunEvent } from '../api/types'

export const STAGES = [
  { key: 'shodhana', dev: 'शोधन', name: 'SHODHANA', what: 'mask · clip · detrend', match: /shodhana|clean|detrend|fetch|download|mast/i },
  { key: 'anveshana', dev: 'अन्वेषण', name: 'ANVESHANA', what: 'BLS → TLS search', match: /anveshana|search|bls|tls|period/i },
  { key: 'viveka', dev: 'विवेक', name: 'VIVEKA', what: 'physics + ML score', match: /viveka|vet|test|score|fit|classif/i },
  { key: 'pramana', dev: 'प्रमाण', name: 'PRAMANA', what: 'rank · store', match: /pramana|store|rank|save|persist/i },
  { key: 'drishti', dev: 'दृष्टि', name: 'DRISHTI', what: 'ready for review', match: /drishti|explain|review|done/i },
]

export interface LogLine { t: string; msg: string; tone: 'info' | 'good' | 'warn' | 'bad' }

function stageIndexOf(e: RunEvent): number {
  const s = String(e.stage ?? e.name ?? e.step ?? '')
  const i = STAGES.findIndex((x) => x.match.test(s))
  return i
}

function describe(e: RunEvent): string {
  const details = Object.entries(e)
    .filter(([k]) => k !== 'type' && k !== 'ts')
    .map(([k, v]) => `${k}=${typeof v === 'object' ? JSON.stringify(v) : String(v)}`)
    .join('  ')
  return `${e.type.padEnd(16)} ${details}`.slice(0, 160)
}

/**
 * Streams /api/v1/ws/runs/{id}. Turns events into: stage index (0–4, 5 = complete),
 * progress %, a log, and candidate IDs found. Unknown event types are logged, never dropped.
 */
export function useRunSocket(runId: string | null) {
  const [stage, setStage] = useState(-1)
  const [progress, setProgress] = useState(0)
  const [log, setLog] = useState<LogLine[]>([])
  const [found, setFound] = useState<RunEvent[]>([])
  const [status, setStatus] = useState<'idle' | 'running' | 'complete' | 'failed'>('idle')
  const wsRef = useRef<WebSocket | null>(null)

  useEffect(() => {
    if (!runId) return
    setStage(0); setProgress(2); setLog([]); setFound([]); setStatus('running')
    const push = (msg: string, tone: LogLine['tone'] = 'info') =>
      setLog((l) => [...l.slice(-200), { t: new Date().toLocaleTimeString([], { hour12: false }), msg, tone }])

    const handle = (e: RunEvent) => {
      const type = e.type
      const si = stageIndexOf(e)
      if (type === 'stage_started' && si >= 0) setStage((s) => Math.max(s, si))
      if (type === 'stage_done' && si >= 0) setStage((s) => Math.max(s, si + 1))
      if (type === 'candidate_found') { setFound((f) => [...f, e]); setStage((s) => Math.max(s, 2)) }
      if (type === 'progress') {
        const p = Number(e.percent ?? e.progress ?? (Number(e.processed) / Number(e.total)) * 100)
        if (Number.isFinite(p)) setProgress(Math.max(2, Math.min(99, p <= 1 ? p * 100 : p)))
      }
      if (type === 'star_done') setStage((s) => Math.max(s, 3))
      if (type === 'run_complete') { setStage(5); setProgress(100); setStatus('complete') }
      if (type === 'run_failed' || type === 'error') setStatus('failed')
      push(describe(e), type === 'candidate_found' ? 'good' : type.includes('fail') || type === 'error' ? 'bad' : type.startsWith('stage') ? 'warn' : 'info')
    }

    if (api.useMock) {
      // Demo mode: replay a typical event sequence.
      const seq: RunEvent[] = [
        { type: 'run_started' }, { type: 'stage_started', stage: 'shodhana' }, { type: 'stage_done', stage: 'shodhana' },
        { type: 'stage_started', stage: 'anveshana' }, { type: 'stage_done', stage: 'anveshana' },
        { type: 'stage_started', stage: 'viveka' },
        { type: 'candidate_found', candidate_id: 'k10b', star_id: 'Kepler-10', period_days: 0.8375 },
        { type: 'candidate_found', candidate_id: 'k10c', star_id: 'Kepler-10', period_days: 45.294 },
        { type: 'stage_done', stage: 'viveka' }, { type: 'stage_started', stage: 'pramana' }, { type: 'star_done', star_id: 'Kepler-10' },
        { type: 'stage_done', stage: 'pramana' }, { type: 'stage_started', stage: 'drishti' }, { type: 'run_complete' },
      ]
      const timers = seq.map((e, i) => setTimeout(() => { handle(e); setProgress((p) => (e.type === 'run_complete' ? 100 : Math.max(p, ((i + 1) / seq.length) * 100))) }, 600 * (i + 1)))
      return () => timers.forEach(clearTimeout)
    }

    const ws = new WebSocket(api.runSocketUrl(runId))
    wsRef.current = ws
    ws.onopen = () => push(`websocket connected · run ${runId}`, 'good')
    ws.onmessage = (m) => { try { handle(JSON.parse(m.data)) } catch { push(String(m.data)) } }
    ws.onerror = () => push('websocket error: is the backend running on the proxied port?', 'bad')
    ws.onclose = () => push('websocket closed')
    return () => ws.close()
  }, [runId])

  return { stage, progress, log, found, status }
}
