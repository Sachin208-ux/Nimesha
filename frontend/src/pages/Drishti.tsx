import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api/client'
import { fmt, readInvestigation, shapeScore, sizeClass, testRows, VERDICT_LONG, type InvestigationView } from '../api/adapters'
import { useApi } from '../hooks/useApi'
import { ErrorBox, Footer, PageHeader, Panel, Spinner, V } from '../components/ui'
import { LightCurve, OrbitView } from '../components/visuals'

export default function Drishti() {
  const { id = '' } = useParams()
  const cand = useApi(() => api.getCandidate(id), [id])
  const all = useApi(() => api.listCandidates({ limit: 200 }), [])
  const c = cand.data
  const siblings = c && all.data ? all.data.items.filter((x) => x.star_id === c.star_id && x.verdict === 'PC') : []

  const [inv, setInv] = useState<{ state: 'idle' | 'busy' | 'done' | 'error'; view?: InvestigationView; err?: string }>({ state: 'idle' })
  const investigate = async () => {
    setInv({ state: 'busy' })
    try {
      const r = await api.investigate(id)
      setInv({ state: 'done', view: readInvestigation(r) })
      cand.reload() // the verdict may have changed
    } catch (e) { setInv({ state: 'error', err: (e as Error).message }) }
  }

  const [reviewer, setReviewer] = useState('')
  const [rv, setRv] = useState<{ state: 'idle' | 'busy' | 'error'; err?: string }>({ state: 'idle' })
  const review = async (decision: 'accept' | 'reject') => {
    setRv({ state: 'busy' })
    try {
      const updated = await api.review(id, decision, reviewer ? `reviewer: ${reviewer}` : undefined)
      cand.setData((d) => (d ? { ...d, ...updated } : d))
      setRv({ state: 'idle' })
    } catch (e) { setRv({ state: 'error', err: (e as Error).message }) }
  }

  const status = c?.review_status ?? 'pending'
  const conf = c?.confidence ?? null
  const ringDash = conf == null ? '0 439.8' : `${((conf / 100) * 439.8).toFixed(1)} 439.8`
  const title = c ? `${c.star_id.toUpperCase()} · ${fmt.period(c.period_days)} D` : 'LOADING…'
  const kind = c ? sizeClass(c.rp_earth) : null

  return (
    <div className="page">
      <PageHeader
        crumb={<><Link to="/candidates">CANDIDATES</Link> / {c?.star_id.toUpperCase() ?? '…'}</>}
        title={title}
        sub={c ? `${kind ? kind.charAt(0).toUpperCase() + kind.slice(1) : 'Signal'} on a ${fmt.period(c.period_days)}-day orbit. Inspect the evidence, run the investigator, then accept or reject it.` : 'Loading candidate…'}
        right={c && (
          <div className="chips">
            <span className={`chip ${c.verdict === 'PC' ? 'pc' : c.verdict == null ? 'unset' : 'bad'}`} style={{ padding: '8px 14px', fontSize: 12 }}>{c.verdict ? VERDICT_LONG[c.verdict] ?? c.verdict : 'VERDICT NOT SET'}</span>
            <span className="chip" style={{ padding: '8px 14px', fontSize: 12, borderColor: status === 'accepted' ? 'var(--mint)' : status === 'rejected' ? 'var(--alert)' : 'var(--amber)', color: status === 'accepted' ? '#02140d' : status === 'rejected' ? 'var(--alert)' : 'var(--amber)', background: status === 'accepted' ? 'var(--mint)' : 'transparent' }}>
              {status === 'accepted' ? '✓ ACCEPTED' : status === 'rejected' ? '✕ REJECTED' : 'AWAITING REVIEW'}
            </span>
          </div>
        )}
      />
      {cand.error && <ErrorBox msg={cand.error} onRetry={cand.reload} />}

      <div className="row boot" style={{ animationDelay: '.2s' }}>
        <Panel title="CONFIDENCE" right="CALIBRATED" style={{ flex: '3 1 480px' }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 24, alignItems: 'center', marginTop: 14 }}>
            <svg width="170" height="170" viewBox="0 0 170 170" role="img" aria-label={conf == null ? 'Confidence not available' : `Confidence ${conf} out of 100`}>
              <circle cx="85" cy="85" r="70" fill="none" stroke="rgba(127,230,190,.14)" strokeWidth="10" />
              {conf != null && <circle key={id} className="ring-anim" cx="85" cy="85" r="70" fill="none" stroke="#7FE6BE" strokeWidth="10" strokeDasharray={ringDash} transform="rotate(-90 85 85)" />}
              <text x="85" y="92" textAnchor="middle" fill="#EFFFF8" fontFamily="Chakra Petch" fontWeight="700" fontSize="46">{conf ?? '—'}</text>
              <text x="85" y="114" textAnchor="middle" fill="#5FA88C" fontFamily="JetBrains Mono" fontSize="10" letterSpacing="2">/ 100</text>
            </svg>
            <div style={{ flex: '1 1 220px', display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: '14px 18px' }}>
              {[
                ['PERIOD', fmt.period(c?.period_days), ' d'], ['RADIUS', fmt.rp(c?.rp_earth), ' R⊕'],
                ['DEPTH', fmt.ppm(c?.depth_ppm), ' ppm'], ['DURATION', c?.duration_hours?.toFixed(2), ' h'],
                ['SNR', c?.snr?.toFixed(1), ''], ['MISSION', c?.mission.toUpperCase(), ''],
              ].map(([k, v, s]) => (
                <div key={k}><div className="label">{k}</div><div className="big" style={{ fontWeight: 600, fontSize: 22 }}><V v={v} w={80} suffix={s ?? ''} /></div></div>
              ))}
            </div>
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 10, marginTop: 18, padding: '12px 14px', border: '1px solid rgba(127,230,190,.3)' }}>
            <span style={{ fontSize: 12, letterSpacing: '.12em', color: 'var(--mint-soft)' }}>LIGHT-CURVE SHAPE MODEL</span>
            <span className="big" style={{ fontSize: 22 }}>{c ? (shapeScore(c) ?? <span style={{ fontSize: 13, color: 'var(--dim)' }}>not scored</span>) : <V v={null} w={70} />}</span>
          </div>
        </Panel>

        <Panel title={`SYSTEM VIEW · ${c?.star_id.toUpperCase() ?? ''}`} right="NOT TO SCALE" style={{ flex: '2 1 320px' }}>
          <div style={{ marginTop: 10 }}>
            {siblings.length ? <OrbitView planets={siblings.map((x) => ({ label: `${fmt.period(x.period_days)} d${x.id === id ? ' ◂' : ''}`, period: x.period_days, selected: x.id === id }))} height={260} /> : <div style={{ padding: 40, textAlign: 'center' }}><V v={null} w={180} /></div>}
          </div>
        </Panel>
      </div>

      <Panel className="boot" style={{ animationDelay: '.3s' }}>
        <LightCurve plots={cand.loading ? undefined : c?.plots} period={c?.period_days ?? null} />
      </Panel>

      <div className="row boot" style={{ alignItems: 'flex-start', animationDelay: '.4s' }}>
        <Panel title="VIVEKA · PHYSICS TESTS" right="FROM CANDIDATE.TESTS" style={{ flex: '3 1 480px' }}>
          <table className="ht" style={{ marginTop: 12 }}>
            <thead><tr><th scope="col" style={{ width: '40%' }}>TEST</th><th scope="col" style={{ width: '25%' }}>VALUE</th><th scope="col" style={{ width: '35%' }}>PLANET-LIKE WHEN</th></tr></thead>
            <tbody>
              {testRows(c?.tests ?? {}).map((t) => (
                <tr key={t.name}><th scope="row" style={{ fontWeight: 500 }}>{t.name}</th><td style={{ color: 'var(--bright)' }}>{c ? (t.value ?? <span style={{ color: 'var(--dim)' }}>not computed</span>) : <V v={null} w={60} />}</td><td style={{ color: 'var(--muted)' }}>{t.hint}</td></tr>
              ))}
            </tbody>
          </table>
          <div style={{ marginTop: 18, padding: 14, borderLeft: '2px solid var(--mint)', background: 'rgba(127,230,190,.06)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, letterSpacing: '.14em', color: 'var(--dim)' }}><span>EXPLAINER NOTE</span><span>GROUNDED IN THE EVIDENCE</span></div>
            <p style={{ fontSize: 14, lineHeight: 1.7, color: c?.explanation ? 'var(--bright)' : 'var(--dim)', margin: '8px 0 0' }}>{c ? c.explanation ?? 'No explainer note for this candidate yet.' : <V v={null} w={300} />}</p>
          </div>
        </Panel>

        <div style={{ flex: '2 1 320px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: 16 }}>
          <Panel>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
              <div className="pt"><span className="pt-title">INVESTIGATOR AGENT</span></div>
              <button className="btn" style={{ fontSize: 12 }} onClick={investigate} disabled={inv.state === 'busy' || !c || status !== 'pending'}>{inv.state === 'busy' ? 'RUNNING…' : inv.state === 'done' ? 'RUN AGAIN' : 'RUN'}</button>
            </div>
            <div style={{ marginTop: 16, minHeight: 60 }}>
              {status !== 'pending' && <div style={{ fontSize: 12, color: 'var(--dim)' }}>Investigation is locked after a human review.</div>}
              {inv.state === 'idle' && <div style={{ fontSize: 12.5, color: 'var(--dim)', lineHeight: 1.6 }}>The agent plans catalogue checks (SIMBAD, Gaia DR3, Exoplanet Archive), runs them, and fixed rules decide whether the verdict changes.</div>}
              {inv.state === 'busy' && <div style={{ display: 'flex', gap: 8, alignItems: 'center', fontSize: 12, color: 'var(--amber)' }}><Spinner />QUERYING CATALOGUES…</div>}
              {inv.state === 'error' && <div className="error">{inv.err}</div>}
              {inv.view?.steps.map((s, i) => (
                <div key={i} className="in" style={{ display: 'flex', gap: 12, animationDelay: `${i * 0.15}s` }}>
                  <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}><span style={{ width: 10, height: 10, background: 'var(--mint)', marginTop: 4 }} /><span style={{ flex: 1, width: 1, background: 'rgba(127,230,190,.3)', minHeight: 22 }} /></div>
                  <div style={{ paddingBottom: 14 }}><div style={{ fontSize: 11, letterSpacing: '.14em', color: 'var(--mint-soft)' }}>{s.tool}</div><div style={{ fontSize: 13, color: 'var(--bright)', marginTop: 2, wordBreak: 'break-word' }}>{s.result}</div></div>
                </div>
              ))}
            </div>
            <div style={{ marginTop: 6, padding: 14, border: '1px solid rgba(127,230,190,.35)', background: 'rgba(127,230,190,.04)' }}>
              <div style={{ fontSize: 11, letterSpacing: '.14em', color: 'var(--mint-soft)' }}>FINDINGS</div>
              {inv.state !== 'done' ? (
                <div style={{ fontSize: 12.5, color: 'var(--dim)', marginTop: 8, lineHeight: 1.6 }}>Nothing yet. Press RUN to check this candidate against the catalogues.</div>
              ) : (
                <div className="in" style={{ display: 'flex', flexDirection: 'column', gap: 8, marginTop: 10 }}>
                  <div className="kv"><span>CHECKS RUN</span><span>{inv.view?.steps.length ?? 0}</span></div>
                  {inv.view?.before && <div className="kv"><span>VERDICT BEFORE</span><span>{inv.view.before}</span></div>}
                  <div className="kv"><span>VERDICT AFTER</span><span>{inv.view?.after ?? c?.verdict ?? 'UNSET'}</span></div>
                  {inv.view?.changed != null && <div className="kv"><span>CHANGED</span><span style={{ color: inv.view.changed ? 'var(--amber)' : 'var(--mint)' }}>{inv.view.changed ? 'YES' : 'NO'}</span></div>}
                  {inv.view?.summary && <div style={{ fontSize: 12.5, color: 'var(--text)', lineHeight: 1.6 }}>{inv.view.summary}</div>}
                </div>
              )}
            </div>
          </Panel>

          <Panel title="HUMAN REVIEW" right="STORED FOR FUTURE RETRAINING">
            <label htmlFor="d-rv" className="label" style={{ display: 'block', marginTop: 16 }}>REVIEWER (OPTIONAL, SAVED IN THE NOTE)</label>
            <input id="d-rv" className="input" style={{ marginTop: 8, fontSize: 14 }} value={reviewer} onChange={(e) => setReviewer(e.target.value)} placeholder="your name" />
            <div style={{ display: 'flex', gap: 10, marginTop: 14 }}>
              <button className="btn" style={{ flex: 1, minHeight: 50, background: 'rgba(127,230,190,.12)' }} disabled={rv.state === 'busy' || !c} onClick={() => review('accept')}>[ ACCEPT ]</button>
              <button className="btn danger" style={{ flex: 1, minHeight: 50 }} disabled={rv.state === 'busy' || !c} onClick={() => review('reject')}>[ REJECT ]</button>
            </div>
            {rv.state === 'error' && <div className="error" style={{ marginTop: 10 }}>{rv.err}</div>}
            <div style={{ fontSize: 12, color: 'var(--dim)', marginTop: 12 }}>
              {status === 'pending' ? 'Your verdict is stored for future retraining.' : `Saved as ${status}. You can change it at any time.`}
            </div>
          </Panel>
        </div>
      </div>
      <Footer note="GET /API/V1/CANDIDATES/{ID}" />
    </div>
  )
}
export function DrishtiEmpty() {
  return (
    <div className="page">
      <PageHeader crumb="DRISHTI" title="DRISHTI" sub="Candidate review, one candidate at a time." />
      <Panel className="boot" style={{ animationDelay: '.2s' }}>
        <div style={{ minHeight: 520, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', padding: '40px 20px' }}>
          <svg width="260" height="260" viewBox="0 0 260 260" aria-hidden="true">
            <circle cx="130" cy="130" r="120" fill="none" stroke="#7FE6BE" strokeOpacity=".35" />
            <circle cx="130" cy="130" r="80" fill="none" stroke="#7FE6BE" strokeOpacity=".25" strokeDasharray="3 7" />
            <circle cx="130" cy="130" r="40" fill="none" stroke="#7FE6BE" strokeOpacity=".25" />
            <path d="M130 0V60M130 200V260M0 130H60M200 130H260" stroke="#7FE6BE" strokeOpacity=".45" />
            <g style={{ transformOrigin: '130px 130px', animation: 'hud-spin 5s linear infinite' }}>
              <path d="M130 130 L130 10 A120 120 0 0 1 215 45 Z" fill="#7FE6BE" opacity=".14" /><path d="M130 130 L130 10" stroke="#A8F5D8" strokeWidth="1.2" />
            </g>
          </svg>
          <div className="blink" style={{ fontSize: 12, letterSpacing: '.24em', color: 'var(--amber)', marginTop: 24 }}>NO TARGET LOCKED</div>
          <h2 className="big" style={{ fontSize: 32, letterSpacing: '.08em', margin: '10px 0 0' }}>Pick a candidate to review</h2>
          <p style={{ fontSize: 13.5, color: 'var(--mint-soft)', lineHeight: 1.7, maxWidth: 520, margin: '10px 0 0' }}>
            Drishti shows one candidate at a time: its light curves, physics tests, shape-model score, investigator findings and your review.
          </p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, justifyContent: 'center', marginTop: 24 }}>
            <Link className="btn" to="/candidates">[ BROWSE CANDIDATES ]</Link>
            <Link className="btn ghost" to="/mission">[ START A HUNT ]</Link>
          </div>
        </div>
      </Panel>
      <Footer note="/DRISHTI WITH NO CANDIDATE SELECTED" />
    </div>
  )
}
