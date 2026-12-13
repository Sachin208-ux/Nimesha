import { useMemo, useState } from 'react'
import { api } from '../api/client'
import { fmt, readMetrics } from '../api/adapters'
import { useApi } from '../hooks/useApi'
import { ErrorBox, Footer, PageHeader, Panel, V } from '../components/ui'

// Not served by the backend: this is the rating Adaption's Adaptive Data tool gave our training set.
// Update it here if you re-run Adaption.
const ADAPTION_RATING = { grade: 'A', score: '9/10' }
// The fine-tuned Explainer model trained with AutoScientist (shown if explainer_eval.json has no model name).
const TUNED_MODEL_LABEL = 'Qwen3.5-4B · AutoScientist'

export default function Pramana() {
  const { data, error, loading, reload } = useApi(() => api.metrics(), [])
  const m = useMemo(() => (data ? readMetrics(data) : null), [data])
  const [pt, setPt] = useState(-1)
  const [cell, setCell] = useState<{ d: number; p: number; ok: boolean | null } | null>(null)

  const tiles = [
    { label: 'KNOWN PLANETS', big: m?.known.found != null && m.known.total != null ? `${m.known.found} / ${m.known.total}` : null, text: m?.known.pc != null && m.known.total != null ? `correct period · ${m.known.pc}/${m.known.total} labelled PC` : 'correct period', color: 'var(--mint)' },
    { label: 'BINARY REJECTED', big: m?.known.binaryRejected == null ? null : m.known.binaryRejected ? '1 / 1' : '0 / 1', text: m?.known.binaryName ? `${m.known.binaryName} named as EB` : 'known eclipsing binary', color: 'var(--mint)' },
    { label: 'PR-AUC', big: fmt.dec(m?.cls.prAuc), text: 'held-out Kepler stars', color: 'var(--bright)' },
    { label: 'ROC-AUC', big: fmt.dec(m?.cls.rocAuc), text: 'held-out Kepler stars', color: 'var(--bright)' },
    { label: 'CALIBRATION ECE', big: fmt.dec(m?.cls.ece), text: 'after isotonic calibration', color: 'var(--amber)' },
    { label: 'TESS CROSS-MISSION', big: fmt.dec(m?.cls.tessRocAuc), text: 'ROC-AUC · honest failure, gap G3', color: 'var(--alert)' },
    { label: 'SHAPE MODEL PR-AUC', big: fmt.dec(m?.cls.shapePrAuc), text: 'light-curve shape model (LightGBM)', color: 'var(--bright)' },
    { label: 'EB CATCH RATE', big: fmt.pct(m?.cls.ebCatch), text: 'eclipsing binaries flagged', color: 'var(--mint)' },
  ]

  const cal = m?.cls.calibration ?? []
  const X = (v: number) => 40 + v * 300, Y = (v: number) => 260 - v * 250
  const calLine = cal.map((p, i) => `${i ? 'L' : 'M'}${X(p.pred).toFixed(1)} ${Y(p.obs).toFixed(1)}`).join('')
  const inj = m?.inj
  const depthsDesc = inj ? [...inj.depths].sort((a, b) => b - a) : []

  return (
    <div className="page">
      <PageHeader crumb="PRAMANA" title="MEASURED, NOT CLAIMED" sub="Known planets, held-out stars, injected transits and an honest cross-mission test: how we know NIMESHA works." />
      {error && <ErrorBox msg={error} onRetry={reload} />}

      <div className="boot" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 16, animationDelay: '.2s' }}>
        {tiles.map((t) => (
          <Panel key={t.label}>
            <div className="label">{t.label}</div>
            <div className="big" style={{ fontSize: 36, marginTop: 4, color: t.color }}>{loading ? <V v={null} w={90} /> : t.big ?? '—'}</div>
            <div style={{ fontSize: 11.5, color: 'var(--muted)', marginTop: 4, lineHeight: 1.5 }}>{t.text}</div>
          </Panel>
        ))}
      </div>

      <div className="row boot" style={{ animationDelay: '.3s' }}>
        <Panel title="RELIABILITY DIAGRAM" right="HOVER A POINT" style={{ flex: '1 1 360px' }}>
          <svg viewBox="0 0 360 300" role="img" aria-label="Reliability diagram: predicted confidence against how often candidates were really planets" style={{ width: '100%', height: 'auto', marginTop: 12 }}>
            <rect x="40" y="10" width="300" height="250" fill="#000" stroke="rgba(127,230,190,.3)" />
            <path d="M40 72.5H340M40 135H340M40 197.5H340M115 10V260M190 10V260M265 10V260" stroke="rgba(127,230,190,.08)" />
            <path d="M40 260 L340 10" stroke="#5FA88C" strokeDasharray="5 5" />
            {calLine && <path d={calLine} fill="none" stroke="#7FE6BE" strokeWidth="2" />}
            {cal.map((p, i) => (
              <circle key={i} cx={X(p.pred)} cy={Y(p.obs)} r={pt === i ? 8 : 5} fill={pt === i ? '#FFE6B0' : '#7FE6BE'} style={{ cursor: 'crosshair' }} onMouseEnter={() => setPt(i)} />
            ))}
            {!cal.length && <text x="190" y="140" textAnchor="middle" fill="#5FA88C" fontFamily="JetBrains Mono" fontSize="11">{loading ? 'loading…' : 'no calibration curve in classifier.json'}</text>}
            <text x="190" y="290" textAnchor="middle" fill="#5FA88C" fontFamily="JetBrains Mono" fontSize="10" letterSpacing="2">PREDICTED</text>
            <text x="14" y="135" textAnchor="middle" fill="#5FA88C" fontFamily="JetBrains Mono" fontSize="10" letterSpacing="2" transform="rotate(-90 14 135)">OBSERVED</text>
          </svg>
          <div style={{ fontSize: 12.5, color: 'var(--amber)', marginTop: 6 }}>
            {pt >= 0 && cal[pt] ? `${Math.round(cal[pt].pred * 100)}% predicted → ${Math.round(cal[pt].obs * 100)}% observed` : 'Points on the dashed line mean the scores are honest.'}
          </div>
        </Panel>

        <Panel title="ABLATION · PR-AUC" right="HELD-OUT, SPLIT BY STAR" style={{ flex: '1 1 360px' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 20, marginTop: 22 }}>
            {(m?.cls.ablation ?? []).map((a) => (
              <div key={a.name}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13 }}><span>{a.name.toUpperCase()}</span><span style={{ color: 'var(--mint)' }}>{a.value.toFixed(3)}</span></div>
                <div style={{ height: 12, border: '1px solid rgba(127,230,190,.3)', marginTop: 8 }}><div className="grow" style={{ height: '100%', width: `${a.value * 100}%`, background: 'var(--mint)' }} /></div>
              </div>
            ))}
            {!loading && !m?.cls.ablation.length && <div style={{ fontSize: 12.5, color: 'var(--dim)' }}>No ablation results in classifier.json.</div>}
          </div>
          <div style={{ marginTop: 24, padding: 14, border: '1px solid var(--amber)', background: 'rgba(255,230,176,.06)' }}>
            <div className="blink" style={{ fontSize: 11, letterSpacing: '.16em', color: 'var(--amber)' }}>▲ CROSS-MISSION ALERT</div>
            <div className="big" style={{ fontWeight: 600, fontSize: 20, marginTop: 4 }}>TESS ROC-AUC {fmt.dec(m?.cls.tessRocAuc) ?? '—'}</div>
            <div style={{ fontSize: 12.5, lineHeight: 1.6, marginTop: 4 }}>The Kepler-trained model does not transfer to TESS signals. An honest result that proves research gap G3: train per mission.</div>
          </div>
        </Panel>
      </div>

      <Panel title="EXPLAINER · ADAPTION AUTOSCIENTIST" right="NOTES PASSING BOTH GUARDRAILS · HELD-OUT STARS" className="boot" style={{ animationDelay: '.35s' }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'stretch', marginTop: 16 }}>
          <div style={{ flex: '1 1 220px', padding: 16, border: '1px solid rgba(127,230,190,.3)' }}>
            <div className="label">BASELINE · {(m?.explainer.baselineModel ?? 'qwen2.5:3b').toUpperCase()}</div>
            <div className="big" style={{ fontSize: 40, marginTop: 4 }}>
              <V v={m?.explainer.baselinePct != null ? `${Math.round(m.explainer.baselinePct)}%` : null} w={90} />{' '}
              {m?.explainer.baselineN != null && <span style={{ fontFamily: 'var(--mono)', fontWeight: 400, fontSize: 12, color: 'var(--muted)' }}>n = {m.explainer.baselineN} held-out stars</span>}
            </div>
            {m?.explainer.baselinePct != null && <div style={{ height: 8, border: '1px solid rgba(127,230,190,.3)', marginTop: 8 }}><div className="grow" style={{ height: '100%', width: `${m.explainer.baselinePct}%`, background: 'var(--dim)' }} /></div>}
          </div>
          <div aria-hidden="true" style={{ display: 'flex', alignItems: 'center', fontSize: 22, color: 'var(--mint)' }}>→</div>
          <div style={{ flex: '1 1 220px', padding: 16, border: '1px solid var(--mint)' }}>
            <div className="label">{(m?.explainer.tunedModel ?? TUNED_MODEL_LABEL).toUpperCase()}</div>
            <div className="big" style={{ fontSize: 40, marginTop: 4 }}>
              {m?.explainer.tunedPct != null ? `${Math.round(m.explainer.tunedPct)}%` : <span style={{ fontSize: 14, color: 'var(--dim)', fontFamily: 'var(--mono)', fontWeight: 400 }}>result not in explainer_eval.json yet</span>}
            </div>
          </div>
          <div style={{ flex: '1 1 220px', padding: 16, border: '1px solid rgba(255,230,176,.5)' }}>
            <div className="label">ADAPTION DATA RATING</div>
            <div className="big" style={{ fontSize: 40, color: 'var(--amber)', marginTop: 4 }}>{ADAPTION_RATING.grade} <span style={{ fontSize: 22, color: 'var(--text)' }}>· {ADAPTION_RATING.score}</span></div>
            <div style={{ fontSize: 11, color: 'var(--dim)', marginTop: 6 }}>TRAINING SET QUALITY · ADAPTIVE DATA</div>
          </div>
        </div>
      </Panel>

      <div className="row boot" style={{ alignItems: 'flex-start', animationDelay: '.4s' }}>
        <Panel title="INJECTION-RECOVERY MAP" right={inj?.overall != null ? `OVERALL COMPLETENESS ${fmt.pct(inj.overall, 0)}` : ''} style={{ flex: '1 1 420px' }}>
          {inj && inj.periods.length && inj.depths.length ? (
            <>
              <div style={{ display: 'grid', gridTemplateColumns: `76px repeat(${inj.periods.length}, 1fr)`, gap: 6, marginTop: 16, fontSize: 11 }}>
                <span />
                {inj.periods.map((p) => <span key={p} style={{ textAlign: 'center', color: 'var(--dim)' }}>{p} D</span>)}
                {depthsDesc.map((d) => (
                  <Row key={d} d={d} periods={inj.periods} cells={inj.cells} active={cell} onHover={setCell} />
                ))}
              </div>
              <div style={{ marginTop: 14, padding: 12, borderLeft: '2px solid var(--mint)', background: 'rgba(127,230,190,.06)', fontSize: 12.5, color: 'var(--bright)' }}>
                {cell ? `DEPTH ${cell.d} ppm · PERIOD ${cell.p} d → ${cell.ok == null ? 'not tested' : cell.ok ? 'RECOVERED at the right period' : 'MISSED'}` : 'Hover a cell to read its injection.'}
              </div>
              {inj.recoveredAt100 && <div className="note" style={{ marginTop: 8 }}>≥ 100 PPM RECOVERED AT EVERY TESTED PERIOD · SHALLOWER ROWS SHOW THE REAL DETECTION LIMIT</div>}
            </>
          ) : (
            <div style={{ marginTop: 16, fontSize: 12.5, color: 'var(--dim)' }}>{loading ? 'Loading…' : 'injection_recovery.json is not available from /metrics.'}</div>
          )}
        </Panel>

        <Panel title="PUBLISHED-PLANET BENCHMARK" right={m?.known.found != null && m.known.total != null ? `${m.known.found} / ${m.known.total} RECOVERED${m.known.pc != null ? ` · ${m.known.pc} / ${m.known.total} PC` : ''}` : ''} style={{ flex: '1 1 480px' }}>
          <table className="ht" style={{ marginTop: 12 }}>
            <thead><tr><th scope="col" style={{ width: '32%' }}>PLANET</th><th scope="col" style={{ width: '15%' }}>MISSION</th><th scope="col" className="num" style={{ width: '18%' }}>PERIOD D</th><th scope="col" style={{ width: '15%' }}>FOUND</th><th scope="col" style={{ width: '20%' }}>VERDICT</th></tr></thead>
            <tbody>
              {(m?.known.rows ?? []).map((r) => (
                <tr key={r.name}>
                  <th scope="row" style={{ fontWeight: 500 }}>{r.name.toUpperCase()}</th>
                  <td style={{ color: 'var(--muted)' }}>{r.mission?.toUpperCase() ?? '—'}</td>
                  <td className="num">{fmt.period(r.period) ?? '—'}</td>
                  <td style={{ color: r.recovered ? 'var(--mint)' : 'var(--alert)' }}>{r.recovered == null ? '—' : r.recovered ? '■ YES' : '✕ NO'}</td>
                  <td style={{ color: r.verdict === 'PC' ? 'var(--mint)' : 'var(--amber)' }}>{r.verdict ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {!loading && !m?.known.rows.length && <div style={{ fontSize: 12.5, color: 'var(--dim)', marginTop: 12 }}>known_planets.json is not available from /metrics.</div>}
        </Panel>
      </div>
      <Footer note="GET /API/V1/METRICS" />
    </div>
  )
}

function Row({ d, periods, cells, active, onHover }: {
  d: number; periods: number[]; cells: Map<string, boolean | null>
  active: { d: number; p: number } | null; onHover: (c: { d: number; p: number; ok: boolean | null }) => void
}) {
  return (
    <>
      <span style={{ display: 'flex', alignItems: 'center', color: 'var(--dim)' }}>{d} PPM</span>
      {periods.map((p) => {
        const ok = cells.has(`${d}|${p}`) ? cells.get(`${d}|${p}`)! : null
        const on = active?.d === d && active?.p === p
        return (
          <span key={p} className="cell" onMouseEnter={() => onHover({ d, p, ok })}
            style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: 40, fontSize: 13,
              border: `1px solid ${on ? '#FFE6B0' : ok == null ? 'rgba(127,230,190,.15)' : ok ? 'rgba(127,230,190,.45)' : 'rgba(255,138,107,.5)'}`,
              background: ok == null ? 'transparent' : ok ? 'rgba(127,230,190,.14)' : 'rgba(255,138,107,.12)',
              color: ok ? 'var(--mint)' : 'var(--alert)' }}>
            {ok == null ? '·' : ok ? '■' : '✕'}
          </span>
        )
      })}
    </>
  )
}
