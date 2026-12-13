import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { fmt, VERDICT_LONG } from '../api/adapters'
import type { Candidate } from '../api/types'
import { useApi } from '../hooks/useApi'
import { ErrorBox, Footer, PageHeader, Panel, V, VerdictChip } from '../components/ui'
import { MiniFold } from '../components/visuals'

const FILTERS = ['ALL', 'PC', 'EB', 'SPOT', 'SYS', 'OTHER', 'UNSET'] as const
type F = (typeof FILTERS)[number]
const match = (c: Candidate, f: F) => f === 'ALL' || (f === 'UNSET' ? c.verdict == null : c.verdict === f)
const confColor = (c: number | null) => (c == null ? 'var(--dim)' : c >= 80 ? 'var(--mint)' : c >= 40 ? 'var(--amber)' : 'var(--alert)')

export default function Candidates() {
  const { data, error, loading, reload } = useApi(() => api.listCandidates({ limit: 200 }), [])
  const [filter, setFilter] = useState<F>('ALL')
  const [q, setQ] = useState('')
  const [selId, setSelId] = useState<string | null>(null)

  const items = useMemo(
    () => [...(data?.items ?? [])].sort((a, b) => (b.confidence ?? -1) - (a.confidence ?? -1)),
    [data],
  )
  const counts = useMemo(() => Object.fromEntries(FILTERS.map((f) => [f, items.filter((c) => match(c, f)).length])) as Record<F, number>, [items])
  const shown = items.filter((c) => match(c, filter) && (!q.trim() || c.star_id.toLowerCase().includes(q.trim().toLowerCase())))
  useEffect(() => { if (!selId && items[0]) setSelId(items[0].id) }, [items, selId])
  const sel = items.find((c) => c.id === selId) ?? null
  const detail = useApi(() => (selId ? api.getCandidate(selId) : Promise.resolve(null)), [selId])

  return (
    <div className="page">
      <PageHeader crumb="CANDIDATES" title="EVERY SIGNAL, RANKED" sub="Calibrated confidence and a named verdict for every signal. Filter, search, and click a row to preview it." />
      {error && <ErrorBox msg={error} onRetry={reload} />}

      <div className="boot" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 16, animationDelay: '.2s' }}>
        {[
          { label: 'SIGNALS', value: counts.ALL, color: 'var(--bright)' },
          { label: 'PLANET CANDIDATES', value: counts.PC, color: 'var(--mint)' },
          { label: 'IMPOSTORS NAMED', value: counts.EB + counts.SPOT + counts.SYS + counts.OTHER, color: 'var(--alert)' },
          { label: 'NOT YET VETTED', value: counts.UNSET, color: 'var(--amber)' },
        ].map((s) => (
          <Panel key={s.label}><div className="label">{s.label}</div><div className="big" style={{ fontSize: 38, color: s.color, marginTop: 4 }}><V v={loading ? null : s.value} w={50} /></div></Panel>
        ))}
      </div>

      <div className="boot" style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center', justifyContent: 'space-between', animationDelay: '.3s' }}>
        <div role="group" aria-label="Filter by verdict" className="chips">
          {FILTERS.map((f) => (
            <button key={f} aria-pressed={filter === f} className={`chip-btn ${filter === f ? 'on' : ''}`} onClick={() => setFilter(f)}>{f} · {counts[f]}</button>
          ))}
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
          <label htmlFor="c-q" className="label">SEARCH</label>
          <input id="c-q" type="search" className="input" style={{ width: 220, fontSize: 13 }} placeholder="star name…" value={q} onChange={(e) => setQ(e.target.value)} />
          <a className="btn ghost" style={{ fontSize: 12 }} href={api.exportUrl('csv')} download>EXPORT CSV</a>
          <a className="btn ghost" style={{ fontSize: 12 }} href={api.exportUrl('json')} download>EXPORT JSON</a>
        </div>
      </div>

      <div className="row boot" style={{ alignItems: 'flex-start', animationDelay: '.4s' }}>
        <Panel title="RANKED SIGNALS" right={`${shown.length} SHOWN · CLICK A ROW`} style={{ flex: '999 1 640px' }}>
          <div style={{ overflowX: 'auto', marginTop: 12 }}>
            <table className="ht" style={{ minWidth: 680 }}>
              <thead>
                <tr>
                  <th scope="col" style={{ width: '22%' }}>CANDIDATE</th>
                  <th scope="col" style={{ width: '11%' }}>MISSION</th>
                  <th scope="col" className="num" style={{ width: '13%' }}>PERIOD D</th>
                  <th scope="col" className="num" style={{ width: '13%' }}>RADIUS R⊕</th>
                  <th scope="col" style={{ width: '27%' }}>CONFIDENCE</th>
                  <th scope="col" style={{ width: '14%' }}>VERDICT</th>
                </tr>
              </thead>
              <tbody>
                {loading && Array.from({ length: 6 }).map((_, i) => (
                  <tr key={i}>{Array.from({ length: 6 }).map((__, j) => <td key={j}><span className="sk" style={{ width: j === 0 ? 110 : 50 }} /></td>)}</tr>
                ))}
                {shown.map((c) => (
                  <tr key={c.id} className={`clickable ${c.id === selId ? 'sel' : ''}`} onClick={() => setSelId(c.id)}>
                    <th scope="row" style={{ fontFamily: 'var(--display)', fontWeight: 500, fontSize: 15, letterSpacing: '.04em', color: c.id === selId ? 'var(--mint)' : 'var(--bright)' }}>
                      {c.id === selId ? '▸ ' : ''}{c.star_id}
                    </th>
                    <td style={{ color: 'var(--muted)' }}>{c.mission.toUpperCase()}</td>
                    <td className="num">{fmt.period(c.period_days)}</td>
                    <td className="num"><V v={fmt.rp(c.rp_earth)} w={40} /></td>
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                        <div style={{ flex: 1, height: 6, background: 'rgba(127,230,190,.12)' }}>
                          {c.confidence != null && <div className="grow" style={{ height: '100%', width: `${Math.max(c.confidence, 3)}%`, background: confColor(c.confidence) }} />}
                        </div>
                        <span style={{ minWidth: 26, textAlign: 'right', color: confColor(c.confidence) }}>{c.confidence ?? '—'}</span>
                      </div>
                    </td>
                    <td><VerdictChip v={c.verdict} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!loading && shown.length === 0 && <div style={{ padding: '20px 0', fontSize: 13, color: 'var(--dim)' }}>No candidates match. Clear the search or pick another filter.</div>}
        </Panel>

        <Panel title="TARGET PREVIEW" right={sel?.mission.toUpperCase()} style={{ flex: '1 1 300px', maxWidth: 380 }}>
          {sel ? (
            <>
              <div className="big" style={{ fontSize: 30, letterSpacing: '.06em', marginTop: 12 }}>{sel.star_id}</div>
              <div style={{ marginTop: 8 }}><span className={`chip ${sel.verdict === 'PC' ? 'pc' : sel.verdict == null ? 'unset' : 'bad'}`}>{sel.verdict ? VERDICT_LONG[sel.verdict] ?? sel.verdict : 'VERDICT NOT SET'}</span></div>
              <MiniFold plots={detail.loading ? undefined : detail.data?.plots ?? null} />
              <div style={{ display: 'flex', flexDirection: 'column', gap: 9, marginTop: 14 }}>
                <div className="kv"><span>PERIOD</span><span>{fmt.period(sel.period_days)} d</span></div>
                <div className="kv"><span>RADIUS</span><span><V v={fmt.rp(sel.rp_earth)} suffix=" R⊕" /></span></div>
                <div className="kv"><span>DEPTH</span><span><V v={fmt.ppm(sel.depth_ppm)} suffix=" ppm" /></span></div>
                <div className="kv"><span>CONFIDENCE</span><span style={{ color: confColor(sel.confidence) }}><V v={sel.confidence} suffix=" / 100" /></span></div>
              </div>
              <div style={{ marginTop: 14, padding: 12, borderLeft: '2px solid var(--mint)', background: 'rgba(127,230,190,.06)', fontSize: 12.5, lineHeight: 1.6, color: sel.explanation ? 'var(--text)' : 'var(--dim)' }}>
                {sel.explanation ?? 'No explainer note for this candidate yet.'}
              </div>
              <Link to={`/drishti/${sel.id}`} className="btn" style={{ width: '100%', marginTop: 16 }}>[ OPEN IN DRISHTI ]</Link>
            </>
          ) : (
            <div style={{ marginTop: 14, fontSize: 13, color: 'var(--dim)' }}>{loading ? 'Loading…' : 'No candidate selected.'}</div>
          )}
        </Panel>
      </div>
      <Footer note="GET /API/V1/CANDIDATES" />
    </div>
  )
}
