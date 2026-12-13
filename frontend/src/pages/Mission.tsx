import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { fmt, readyChecks } from '../api/adapters'
import type { Mission as M } from '../api/types'
import { useApi } from '../hooks/useApi'
import { STAGES, useRunSocket } from '../hooks/useRunSocket'
import { Footer, PageHeader, Panel, Spinner, VerdictChip } from '../components/ui'

const QUICK: [string, M][] = [['Kepler-10', 'Kepler'], ['K2-236', 'K2'], ['TOI-4603', 'TESS'], ['Kepler-16', 'Kepler']]
const TONE = { info: 'var(--mint-soft)', good: 'var(--mint)', warn: 'var(--amber)', bad: 'var(--alert)' }

export default function Mission() {
  const [stars, setStars] = useState('Kepler-10')
  const [mission, setMission] = useState<M>('Kepler')
  const [runId, setRunId] = useState<string | null>(null)
  const [startErr, setStartErr] = useState<string | null>(null)
  const [starting, setStarting] = useState(false)
  const run = useRunSocket(runId)
  const readyz = useApi(() => api.readyz(), [])
  const results = useApi(
    () => (runId && run.status === 'complete' ? api.listCandidates({ run_id: runId }) : Promise.resolve(null)),
    [runId, run.status],
  )

  const running = run.status === 'running'
  const start = async () => {
    const ids = stars.split(/[\s,]+/).map((s) => s.trim()).filter(Boolean)
    if (!ids.length) { setStartErr('Enter at least one star ID.'); return }
    setStartErr(null); setStarting(true)
    try {
      const r = await api.createRun(ids, mission)
      setRunId(null); setTimeout(() => setRunId(r.id), 0)
    } catch (e) { setStartErr((e as Error).message) } finally { setStarting(false) }
  }

  const pct = Math.round(run.progress)
  const dash = `${((pct / 100) * 439.8).toFixed(1)} 439.8`
  const checks = readyChecks(readyz.data)

  return (
    <div className="page">
      <PageHeader crumb="MISSION" title="LAUNCH A HUNT" sub="Pick a star, initiate the hunt, and watch every stage of the pipeline run live over the WebSocket." />
      <div className="row boot" style={{ alignItems: 'stretch', animationDelay: '.25s' }}>
        <div style={{ flex: '1 1 320px', maxWidth: 400, display: 'flex', flexDirection: 'column', gap: 16 }}>
          <Panel title="TARGET ACQUISITION" right="STEP 1">
            <label htmlFor="m-star" className="label" style={{ display: 'block', marginTop: 18 }}>STAR IDS · KIC / TIC / NAME (COMMA-SEPARATED)</label>
            <input id="m-star" className="input" style={{ marginTop: 8 }} value={stars} onChange={(e) => setStars(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && !running && start()} />
            <div className="label" style={{ marginTop: 18 }}>MISSION</div>
            <div role="group" aria-label="Mission" className="chips" style={{ marginTop: 8 }}>
              {(['Kepler', 'K2', 'TESS'] as M[]).map((x) => (
                <button key={x} aria-pressed={mission === x} className={`chip-btn ${mission === x ? 'on' : ''}`} style={{ flex: 1 }} onClick={() => setMission(x)}>{x.toUpperCase()}</button>
              ))}
            </div>
            <div className="label" style={{ marginTop: 18 }}>QUICK TARGETS</div>
            <div className="chips" style={{ marginTop: 8 }}>
              {QUICK.map(([s, mm]) => <button key={s} className="chip-btn" onClick={() => { setStars(s); setMission(mm) }}>{s}</button>)}
            </div>
            <button className="btn" style={{ width: '100%', marginTop: 22, minHeight: 52, fontSize: 14, letterSpacing: '.18em' }} onClick={start} disabled={running || starting}>
              {starting ? 'STARTING…' : running ? '[ HUNTING… ]' : run.status === 'complete' ? '[ RUN AGAIN ]' : '[ INITIATE HUNT ]'}
            </button>
            {startErr && <div className="error" style={{ marginTop: 12 }}>{startErr}</div>}
          </Panel>

          <Panel title="BACKEND STATUS" right="/READYZ">
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12, marginTop: 16, fontSize: 12.5 }}>
              {readyz.loading && <div style={{ color: 'var(--dim)' }}>checking…</div>}
              {readyz.error && <div style={{ color: 'var(--alert)' }}>unreachable</div>}
              {Object.entries(checks).map(([k, v]) => (
                <div key={k} style={{ display: 'grid', gridTemplateColumns: 'auto 1fr auto', gap: 10, alignItems: 'center' }}>
                  <span className="dot" style={{ width: 8, height: 8, background: v === 'ok' ? 'var(--mint)' : 'var(--alert)' }} />
                  <span>{k.toUpperCase()}</span><span style={{ color: v === 'ok' ? 'var(--mint)' : 'var(--alert)' }}>{v.toUpperCase()}</span>
                </div>
              ))}
            </div>
            <div style={{ marginTop: 16, fontSize: 12, color: 'var(--dim)', lineHeight: 1.6 }}>Batch hunt: enter several IDs separated by commas. Each star runs as its own parallel task.</div>
          </Panel>
        </div>

        <div style={{ flex: '999 1 560px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: 16 }}>
          <Panel>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 24, alignItems: 'center' }}>
              <svg width="150" height="150" viewBox="0 0 160 160" role="img" aria-label={`Run progress ${pct} percent`}>
                <circle cx="80" cy="80" r="70" fill="none" stroke="rgba(127,230,190,.15)" strokeWidth="8" />
                <circle cx="80" cy="80" r="70" fill="none" stroke="#7FE6BE" strokeWidth="8" strokeDasharray={dash} transform="rotate(-90 80 80)" style={{ transition: 'stroke-dasharray .8s ease' }} />
                <circle cx="80" cy="80" r="26" fill="#FFE6B0" opacity=".9" />
                <g className="transit-sm"><circle cx="80" cy="84" r="7" fill="#020806" stroke="#7FE6BE" strokeWidth=".8" /></g>
              </svg>
              <div style={{ flex: '1 1 280px', minWidth: 0 }}>
                <div className="label">{runId ? `RUN ${runId.slice(0, 8).toUpperCase()} · ${mission.toUpperCase()}` : 'RUN · NOT STARTED'}</div>
                <div className="big" style={{ fontSize: 34, letterSpacing: '.08em' }}>{(stars.split(',')[0] || 'TARGET').trim().toUpperCase()}</div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14, marginTop: 6, fontSize: 13 }}>
                  <span style={{ color: running ? 'var(--amber)' : run.status === 'complete' ? 'var(--mint)' : run.status === 'failed' ? 'var(--alert)' : 'var(--dim)' }}>
                    ● {running ? 'RUNNING' : run.status === 'complete' ? 'COMPLETE' : run.status === 'failed' ? 'FAILED' : 'STANDBY'}
                  </span>
                  <span style={{ color: 'var(--amber)' }}>{pct}%</span>
                </div>
                <div style={{ height: 10, border: '1px solid rgba(127,230,190,.4)', marginTop: 14 }}>
                  <div className="stripe" style={{ height: '100%', width: `${pct}%`, backgroundColor: '#7FE6BE', transition: 'width .8s ease' }} />
                </div>
              </div>
            </div>
            <div className="row" style={{ gap: 8, marginTop: 22 }}>
              {STAGES.map((s, i) => {
                const done = run.stage > i, live = run.stage === i && running
                return (
                  <div key={s.key} style={{ flex: '1 1 120px', minWidth: 0, padding: '14px 12px', transition: 'all .4s', border: `1px solid ${done ? 'rgba(127,230,190,.7)' : live ? '#FFE6B0' : 'rgba(127,230,190,.18)'}`, background: done ? 'rgba(127,230,190,.08)' : live ? 'rgba(255,230,176,.08)' : 'transparent', boxShadow: live ? '0 0 24px rgba(255,230,176,.25)' : undefined }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 10, letterSpacing: '.14em' }}>
                      <span style={{ color: done ? 'var(--mint)' : live ? 'var(--amber)' : 'var(--deep)' }}>{done ? 'DONE' : live ? 'RUNNING' : 'QUEUED'}</span>
                      <span style={{ color: 'var(--dim)' }}>0{i + 1}</span>
                    </div>
                    <div style={{ fontFamily: 'var(--deva)', fontWeight: 700, fontSize: 22, marginTop: 8, color: 'var(--bright)' }}>{s.dev}</div>
                    <div style={{ fontSize: 12, letterSpacing: '.1em', color: 'var(--mint-soft)' }}>{s.name}</div>
                    <div style={{ fontSize: 11, color: 'var(--dim)', marginTop: 4 }}>{s.what}</div>
                  </div>
                )
              })}
            </div>
          </Panel>

          <div className="row">
            <Panel title="LIVE LOG · WEBSOCKET" right={`${run.log.length} EVENTS`} style={{ flex: '3 1 380px' }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 7, marginTop: 14, fontSize: 12.5, lineHeight: 1.5, minHeight: 230, maxHeight: 360, overflowY: 'auto' }}>
                {!runId && <div style={{ color: 'var(--dim)' }}>awaiting target… press INITIATE HUNT</div>}
                {run.log.map((l, i) => (
                  <div key={i} className="in" style={{ display: 'flex', gap: 12 }}>
                    <span style={{ color: 'var(--deep)', flex: 'none' }}>{l.t}</span>
                    <span style={{ color: TONE[l.tone], wordBreak: 'break-word' }}>{l.msg}</span>
                  </div>
                ))}
                {running && <div style={{ color: 'var(--mint)' }}><span className="blink">▌</span></div>}
              </div>
            </Panel>
            <Panel title="SIGNALS FOUND" right={String(results.data?.items.length ?? run.found.length)} style={{ flex: '2 1 240px' }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginTop: 14 }}>
                {results.data
                  ? results.data.items.map((c) => (
                    <Link key={c.id} to={`/drishti/${c.id}`} className="in" style={{ display: 'block', padding: 12, border: '1px solid rgba(127,230,190,.35)', color: 'var(--text)' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 10 }}>
                        <span className="big" style={{ fontSize: 17, fontWeight: 600 }}>{c.star_id}</span><VerdictChip v={c.verdict} />
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--dim)', marginTop: 4 }}>
                        P {fmt.period(c.period_days)} d{c.rp_earth != null ? ` · ${c.rp_earth.toFixed(2)} R⊕` : ''}{c.confidence != null ? ` · CONF ${c.confidence}` : ''}
                      </div>
                    </Link>
                  ))
                  : run.found.map((e, i) => (
                    <div key={i} className="in" style={{ padding: 12, border: '1px solid rgba(127,230,190,.35)' }}>
                      <div className="big" style={{ fontSize: 16, fontWeight: 600 }}>{String(e.star_id ?? 'signal')}</div>
                      <div style={{ fontSize: 12, color: 'var(--dim)', marginTop: 4 }}>{e.period_days != null ? `P ${Number(e.period_days).toFixed(4)} d · ` : ''}scoring…</div>
                    </div>
                  ))}
                {running && <div style={{ display: 'flex', gap: 8, alignItems: 'center', fontSize: 12, color: 'var(--amber)' }}><Spinner />SEARCHING…</div>}
                {!runId && <div style={{ fontSize: 12, color: 'var(--dim)', lineHeight: 1.6 }}>No signals yet. Start a hunt to search this star.</div>}
                {results.data && results.data.items.length === 0 && <div style={{ fontSize: 12, color: 'var(--dim)' }}>No significant signal passed the gate (SDE &gt; 7, SNR &gt; 7.1).</div>}
              </div>
            </Panel>
          </div>
        </div>
      </div>
      <Footer note="POST /API/V1/RUNS · WS /API/V1/WS/RUNS/{ID}" />
    </div>
  )
}
