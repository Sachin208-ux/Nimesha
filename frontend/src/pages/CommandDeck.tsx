import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { fmt, readMetrics, readyChecks, sizeClass, VERDICT_LONG } from '../api/adapters'
import type { Candidate, Readyz } from '../api/types'
import { useApi } from '../hooks/useApi'
import { ErrorBox, Footer, Panel, V } from '../components/ui'
import { LightCurve, OrbitView, PlanetRender, Radar, Scope } from '../components/visuals'

/** Featured target: Kepler-10's best candidate if present, otherwise the highest-confidence PC. */
function pickFeatured(items: Candidate[]): Candidate | null {
  const pcs = items.filter((c) => c.verdict === 'PC').sort((a, b) => (b.confidence ?? -1) - (a.confidence ?? -1))
  return pcs.find((c) => /^kepler-10$/i.test(c.star_id)) ?? pcs[0] ?? items[0] ?? null
}

export default function CommandDeck() {
  const metrics = useApi(() => api.metrics(), [])
  const cands = useApi(() => api.listCandidates({ limit: 200 }), [])
  const m = useMemo(() => (metrics.data ? readMetrics(metrics.data) : null), [metrics.data])
  const featured = useMemo(() => (cands.data ? pickFeatured(cands.data.items) : null), [cands.data])
  const detail = useApi(() => (featured ? api.getCandidate(featured.id) : Promise.resolve(null)), [featured?.id])
  const siblings = useMemo(
    () => {
      if (!cands.data || !featured) return []
      const seenPeriods = new Set<string>()
      return cands.data.items
        .filter((c) => c.star_id === featured.star_id && c.verdict === 'PC')
        .sort((a, b) => (b.confidence ?? -1) - (a.confidence ?? -1))
        .filter((c) => {
          const period = fmt.period(c.period_days) ?? String(c.period_days)
          if (seenPeriods.has(period)) return false
          seenPeriods.add(period)
          return true
        })
    },
    [cands.data, featured],
  )

  // System health: real /readyz result, checked on load and on demand.
  const [health, setHealth] = useState<{ state: 'busy' | 'done' | 'error'; data?: Readyz; err?: string }>({ state: 'busy' })
  const check = () => {
    setHealth({ state: 'busy' })
    api.readyz().then((d) => setHealth({ state: 'done', data: d })).catch((e: Error) => setHealth({ state: 'error', err: e.message }))
  }
  useEffect(check, [])

  const f = featured
  return (
    <div className="page">
      <Scope>
        <div style={{ position: 'absolute', left: 28, top: 34, fontSize: 13, lineHeight: 1.8 }}>
          <div className="label">TARGET</div>
          <div className="big" style={{ fontSize: 22, fontWeight: 600 }}><V v={f?.star_id?.toUpperCase()} w={140} /></div>
          <div>MISSION&#160; <V v={f?.mission?.toUpperCase()} w={70} /></div>
          <div>VERDICT&#160; <V v={f ? (f.verdict ? VERDICT_LONG[f.verdict] ?? f.verdict : 'UNSET') : null} w={120} /></div>
        </div>
        <div style={{ position: 'absolute', right: 28, top: 34, textAlign: 'right', fontSize: 13, lineHeight: 1.8 }}>
          <div className="label">STATUS</div>
          {f?.verdict === 'PC' ? <div className="blink" style={{ color: 'var(--amber)', letterSpacing: '.12em' }}>● TRANSIT DETECTED</div> : <div style={{ color: 'var(--dim)' }}>AWAITING CANDIDATES</div>}
          <div>DEPTH&#160; <V v={fmt.ppm(f?.depth_ppm)} w={60} suffix=" ppm" /></div>
        </div>
        <div style={{ position: 'absolute', left: 28, bottom: 30, maxWidth: 540 }}>
          <h1 className="big" style={{ fontSize: 'clamp(56px, 7vw, 104px)', lineHeight: 0.95, letterSpacing: '.14em', margin: 0, textShadow: '0 0 30px rgba(127,230,190,.35)' }}>NIMESHA</h1>
          <p style={{ fontSize: 14, lineHeight: 1.7, color: 'var(--mint-soft)', margin: '12px 0 0' }}>Every planet makes its star blink. We find the blinks in NASA starlight and explain every fake.</p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, marginTop: 20 }}>
            <Link className="btn" to="/mission">[ INITIATE HUNT ]</Link>
            <Link className="btn ghost" to="/candidates">[ VIEW CANDIDATES ]</Link>
          </div>
        </div>
        <div style={{ position: 'absolute', right: 28, bottom: 30, textAlign: 'right' }}>
          <div className="label">PLANET RADIUS</div>
          <div className="big" style={{ fontSize: 32, fontWeight: 600 }}><V v={fmt.rp(f?.rp_earth)} w={90} suffix=" R⊕" /></div>
          <div style={{ fontSize: 12, color: 'var(--mint-soft)' }}>
            PERIOD <V v={fmt.period(f?.period_days)} w={50} suffix=" d" /> · CONF <V v={f?.confidence} w={30} suffix=" %" />
          </div>
        </div>
      </Scope>

      {(metrics.error || cands.error) && <ErrorBox msg={metrics.error || cands.error || ''} onRetry={() => { metrics.reload(); cands.reload() }} />}

      <div className="row boot" style={{ animationDelay: '.35s' }}>
        <Panel title="SYSTEM HEALTH" right="GET /API/V1/READYZ" style={{ flex: '1 1 300px' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginTop: 16, fontSize: 13 }}>
            {health.state === 'done' && health.data
              ? Object.entries(readyChecks(health.data)).map(([k, v]) => (
                <div key={k} className="kv"><span>{k.toUpperCase()}</span><span style={{ color: v === 'ok' ? 'var(--mint)' : 'var(--alert)' }}>{v.toUpperCase()} ■</span></div>
              ))
              : health.state === 'error'
                ? <div style={{ color: 'var(--alert)' }}>UNREACHABLE · {health.err}</div>
                : ['DATABASE', 'REDIS'].map((k) => <div key={k} className="kv"><span>{k}</span><span><V v={null} w={54} /></span></div>)}
          </div>
          <button className="btn" style={{ width: '100%', marginTop: 18, fontSize: 12 }} onClick={check} disabled={health.state === 'busy'}>
            {health.state === 'busy' ? 'CHECKING…' : '[ RECHECK ]'}
          </button>
          {health.data && <div className="note" style={{ marginTop: 8 }}>OVERALL · {health.data.status.toUpperCase()}</div>}
        </Panel>

        <Panel title="DETECTION FLOOR" right="INJECTION GRID" style={{ flex: '1 1 300px' }}>
          <div style={{ fontSize: 13, marginTop: 12, lineHeight: 1.7 }}>
            <div className="kv"><span>≥ 100 PPM RECOVERED (ALL PERIODS)</span><span><V v={m?.inj?.recoveredAt100 == null ? null : m.inj.recoveredAt100 ? 'YES' : 'NO'} w={40} /></span></div>
            <div className="kv"><span>OVERALL COMPLETENESS</span><span><V v={fmt.pct(m?.inj?.overall, 0)} w={40} /></span></div>
            <div className="kv"><span>EARTH-SIZE DIP (REFERENCE)</span><span>≈ 84 ppm</span></div>
          </div>
          <WellGraphic />
        </Panel>

        <Panel title="MISSION LOG" right="GET /API/V1/METRICS" style={{ flex: '1 1 300px' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginTop: 16 }}>
            <div className="kv"><span>KNOWN PLANETS FOUND</span><span><V v={m?.known.found != null && m.known.total != null ? `${m.known.found} / ${m.known.total}` : null} /></span></div>
            <div className="kv"><span>BINARY REJECTED</span><span><V v={m?.known.binaryRejected == null ? null : m.known.binaryRejected ? (m.known.binaryName ?? 'YES').toUpperCase() : 'NO'} /></span></div>
            <div className="kv"><span>PR-AUC (HELD-OUT)</span><span><V v={fmt.dec(m?.cls.prAuc)} /></span></div>
            <div className="kv"><span>ROC-AUC</span><span><V v={fmt.dec(m?.cls.rocAuc)} /></span></div>
            <div className="kv"><span>CALIBRATION ECE</span><span><V v={fmt.dec(m?.cls.ece)} /></span></div>
            <div className="kv"><span>TESS CROSS-MISSION</span><span><V v={fmt.dec(m?.cls.tessRocAuc)} /></span></div>
          </div>
        </Panel>
      </div>

      <div className="row boot" style={{ animationDelay: '.5s' }}>
        <Panel title={`ORBITAL TRAJECTORY · ${f?.star_id?.toUpperCase() ?? '—'}`} right="NOT TO SCALE" style={{ flex: '3 1 520px' }}>
          <div style={{ marginTop: 12 }}>
            {siblings.length ? <OrbitView planets={siblings.map((c) => ({ label: `${fmt.period(c.period_days)} d`, period: c.period_days }))} /> : <div style={{ padding: 40, textAlign: 'center' }}><V v={null} w={200} /></div>}
          </div>
        </Panel>
        <Panel title="CANDIDATE DATA" right={f ? <Link to={`/drishti/${f.id}`}>OPEN IN DRISHTI →</Link> : null} style={{ flex: '2 1 300px' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginTop: 16 }}>
            <div className="kv"><span>TARGET</span><span><V v={f?.star_id?.toUpperCase()} /></span></div>
            <div className="kv"><span>PERIOD</span><span><V v={fmt.period(f?.period_days)} suffix=" d" /></span></div>
            <div className="kv"><span>RADIUS</span><span><V v={fmt.rp(f?.rp_earth)} suffix=" R⊕" /></span></div>
            <div className="kv"><span>DEPTH</span><span><V v={fmt.ppm(f?.depth_ppm)} suffix=" ppm" /></span></div>
            <div className="kv"><span>VERDICT</span><span style={{ color: 'var(--mint)' }}><V v={f ? (f.verdict ? VERDICT_LONG[f.verdict] ?? f.verdict : 'UNSET') : null} /></span></div>
            <div className="kv"><span>CONFIDENCE</span><span style={{ color: 'var(--amber)' }}><V v={f?.confidence} suffix=" %" /></span></div>
          </div>
        </Panel>
      </div>

      <div className="row boot" style={{ animationDelay: '.65s' }}>
        <Panel style={{ flex: '2 1 380px' }}>
          <LightCurve plots={detail.data?.plots} period={f?.period_days ?? null} />
        </Panel>
        <Panel style={{ flex: '1 1 240px' }}><Radar label="PERIOD SEARCH · BLS → TLS" /></Panel>
        <Panel style={{ flex: '1 1 240px' }}>
          <PlanetRender caption={f ? `${(sizeClass(f.rp_earth) ?? 'size pending').toUpperCase()}${f.rp_earth ? ` · ${f.rp_earth.toFixed(2)} R⊕` : ''} · ARTIST VIEW` : 'AWAITING TARGET'} />
        </Panel>
      </div>

      <Footer note="DATA · NASA MAST · EXOPLANET ARCHIVE · TIC · GAIA DR3" />
    </div>
  )
}

function WellGraphic() {
  const d = useMemo(() => {
    let s = ''
    for (let k = 0; k < 9; k++) {
      const y = 10 + k * 9, rx = 140 - k * 15 - k * k * 0.6, ry = 10 - k * 0.8
      s += `M${(150 - rx).toFixed(1)} ${y}a${rx.toFixed(1)} ${ry.toFixed(1)} 0 1 0 ${(2 * rx).toFixed(1)} 0a${rx.toFixed(1)} ${ry.toFixed(1)} 0 1 0 ${(-2 * rx).toFixed(1)} 0`
    }
    for (let j = 0; j < 13; j++) { const x = 10 + (j / 12) * 280; s += `M${x.toFixed(1)} 10 Q${(150 + (x - 150) * 0.25).toFixed(1)} 70 ${(150 + (x - 150) * 0.04).toFixed(1)} 128` }
    return s
  }, [])
  return <svg viewBox="0 0 300 130" aria-hidden="true" style={{ width: '100%', height: 'auto', marginTop: 8 }}><path d={d} fill="none" stroke="#7FE6BE" strokeOpacity=".7" /></svg>
}
