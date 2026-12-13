import { useMemo, useState } from 'react'
import { curvePath, yRangeOf } from '../api/adapters'
import type { PlotData } from '../api/types'
import { dotsPath, rnd } from './ui'

/* Hero scope: a star with a planet crossing it, seen through a targeting reticle. */
export function Scope({ children }: { children?: React.ReactNode }) {
  const [p, setP] = useState<{ x: number; y: number } | null>(null)
  const c = useMemo(() => {
    let streaks = ''
    for (let i = 0; i < 26; i++) {
      const rx = 120 + rnd(i + 40) * 520, ry = 6 + rnd(i + 80) * 40
      streaks += `M${(640 - rx).toFixed(0)} 310a${rx.toFixed(0)} ${ry.toFixed(0)} 0 1 0 ${(2 * rx).toFixed(0)} 0a${rx.toFixed(0)} ${ry.toFixed(0)} 0 1 0 ${(-2 * rx).toFixed(0)} 0`
    }
    let ticks = ''
    for (let x = 340; x <= 940; x += 12) {
      if (Math.abs(x - 640) < 80) continue
      const big = (x - 340) % 60 === 0
      ticks += `M${x} ${310 - (big ? 10 : 5)}V${310 + (big ? 10 : 5)}`
    }
    return { stars: dotsPath(1, 260, 1280, 620, 1.2), streaks, ticks }
  }, [])
  return (
    <div className="hf boot" style={{ animationDelay: '.15s' }}>
      <div
        className="hi"
        style={{ position: 'relative', height: 620, padding: 0, overflow: 'hidden', cursor: 'crosshair' }}
        onMouseMove={(e) => { const b = e.currentTarget.getBoundingClientRect(); setP({ x: Math.round(e.clientX - b.left), y: Math.round(e.clientY - b.top) }) }}
        onMouseLeave={() => setP(null)}
      >
        <svg viewBox="0 0 1280 620" preserveAspectRatio="xMidYMid slice" role="img" aria-label="A star seen through a targeting scope, with a planet crossing in front of it" style={{ position: 'absolute', inset: 0, width: '100%', height: '100%' }}>
          <defs>
            <radialGradient id="hudStar"><stop offset="0" stopColor="#FFFFFF" /><stop offset=".45" stopColor="#FFF1D2" /><stop offset=".8" stopColor="#FFC77A" /><stop offset="1" stopColor="#FF9A4A" /></radialGradient>
            <radialGradient id="hudHalo"><stop offset="0" stopColor="#FFE6B0" stopOpacity=".55" /><stop offset="1" stopColor="#FFE6B0" stopOpacity="0" /></radialGradient>
            <radialGradient id="hudDust"><stop offset="0" stopColor="#FFF1D2" stopOpacity=".35" /><stop offset=".5" stopColor="#C9B48A" stopOpacity=".12" /><stop offset="1" stopColor="#C9B48A" stopOpacity="0" /></radialGradient>
          </defs>
          <rect width="1280" height="620" fill="#000" />
          <path className="tw" d={c.stars} fill="#DFF7EC" />
          <g transform="rotate(-9 640 310)">
            <ellipse cx="640" cy="310" rx="640" ry="70" fill="url(#hudDust)" />
            <path d={c.streaks} fill="none" stroke="#FFF1D2" strokeOpacity=".22" />
          </g>
          <circle cx="640" cy="310" r="190" fill="url(#hudHalo)" />
          <circle cx="640" cy="310" r="74" fill="url(#hudStar)" />
          <g className="transit"><circle cx="640" cy="318" r="13" fill="#030806" stroke="#7FE6BE" strokeOpacity=".6" /></g>
          <ellipse cx="640" cy="310" rx="300" ry="64" fill="none" stroke="#7FE6BE" strokeOpacity=".3" transform="rotate(-9 640 310)" />
          <circle cx="640" cy="310" r="236" fill="none" stroke="#7FE6BE" strokeOpacity=".5" />
          <circle cx="640" cy="310" r="120" fill="none" stroke="#7FE6BE" strokeOpacity=".3" strokeDasharray="3 7" />
          <path d="M640 40V200M640 420V600M330 310H520M760 310H950" stroke="#7FE6BE" strokeOpacity=".55" />
          <path d={c.ticks} stroke="#7FE6BE" strokeOpacity=".55" />
        </svg>
        <div aria-hidden="true" style={{ position: 'absolute', left: '50%', top: 0, transform: 'translateX(-50%)', padding: '6px 26px', border: '1px solid rgba(127,230,190,.5)', borderTop: 0, fontSize: 11, letterSpacing: '.2em', color: 'var(--mint-soft)', background: 'var(--panel)' }}>
          LIVE FEED · TRANSIT MONITOR
        </div>
        {children}
        {p && (
          <div aria-hidden="true" style={{ position: 'absolute', left: p.x, top: p.y, width: 70, height: 70, transform: 'translate(-50%,-50%)', pointerEvents: 'none' }}>
            <svg width="70" height="70" viewBox="0 0 70 70"><path d="M0 12V0H12M58 0H70V12M70 58V70H58M12 70H0V58" fill="none" stroke="#A8F5D8" strokeWidth="1.5" /><circle cx="35" cy="35" r="2" fill="#A8F5D8" /></svg>
            <span style={{ position: 'absolute', left: 78, top: 4, whiteSpace: 'nowrap', fontSize: 11, color: 'var(--mint-soft)', background: 'rgba(2,8,6,.8)', padding: '3px 6px' }}>
              X {String(p.x).padStart(4, '0')} · Y {String(p.y).padStart(4, '0')}
            </span>
          </div>
        )}
      </div>
    </div>
  )
}

export function Radar({ label }: { label: string }) {
  return (
    <div>
      <div style={{ position: 'relative', aspectRatio: '1 / 1', maxWidth: 220, margin: '0 auto' }}>
        <svg viewBox="0 0 200 200" role="img" aria-label="Period search sweep" style={{ width: '100%', height: '100%' }}>
          <circle cx="100" cy="100" r="92" fill="none" stroke="#7FE6BE" strokeOpacity=".5" />
          <circle cx="100" cy="100" r="66" fill="none" stroke="#7FE6BE" strokeOpacity=".35" />
          <circle cx="100" cy="100" r="40" fill="none" stroke="#7FE6BE" strokeOpacity=".35" />
          <path d="M100 4V196M4 100H196" stroke="#7FE6BE" strokeOpacity=".2" />
          <g className="sweep"><path d="M100 100 L100 8 A92 92 0 0 1 165 35 Z" fill="#7FE6BE" opacity=".22" /><path d="M100 100 L100 8" stroke="#A8F5D8" strokeWidth="1.5" /></g>
          <path d="M100 90 L109 106 L91 106 Z" fill="#7FE6BE" />
          <circle className="blink" cx="142" cy="62" r="3.5" fill="#FFE6B0" />
        </svg>
      </div>
      <div style={{ textAlign: 'center', fontSize: 11, letterSpacing: '.12em', color: 'var(--mint-soft)', marginTop: 10 }}>{label}</div>
    </div>
  )
}

/** Planets orbiting a star; sizes/periods are relative, not to scale. */
export function OrbitView({ planets, height = 240 }: { planets: { label: string; period: number; selected?: boolean }[]; height?: number }) {
  const stars = useMemo(() => dotsPath(500, 60, 640, 240, 1), [])
  const periodKey = (period: number) => (period < 10 ? period.toFixed(4) : period.toFixed(2))
  const seen = new Set<string>()
  const sorted = [...planets].sort((a, b) => {
    if (periodKey(a.period) === periodKey(b.period)) return Number(Boolean(b.selected)) - Number(Boolean(a.selected))
    return a.period - b.period
  }).filter((planet) => {
    const key = periodKey(planet.period)
    if (seen.has(key)) return false
    seen.add(key)
    return true
  }).slice(0, 4)
  const radii = [80, 150, 220, 285]
  return (
    <svg viewBox="0 0 640 240" role="img" aria-label="Orbits of the planets found around this star" style={{ width: '100%', height: 'auto', maxHeight: height, display: 'block' }}>
      <path d={stars} fill="#CFF5E4" opacity=".5" />
      <circle cx="320" cy="120" r="26" fill="#FFF1D2" opacity=".18" />
      <circle cx="320" cy="120" r="10" fill="#FFFFFF" />
      {sorted.map((p, i) => {
        const r = radii[i], ry = r * 0.32
        const dur = Math.min(60, 4 + Math.log2(1 + p.period) * 4)
        return (
          <g key={p.label} transform="rotate(-8 320 120)">
            <ellipse cx="320" cy="120" rx={r} ry={ry} fill="none" stroke="#7FE6BE" strokeOpacity={i === 0 ? 0.7 : 0.4} strokeDasharray={i === 0 ? undefined : '4 6'} />
            <circle r={i === 0 ? 5 : 6} fill={i === 0 ? '#7FE6BE' : 'none'} stroke="#EFFFF8" strokeWidth={i === 0 ? 0 : 1.5}>
              <animateMotion dur={`${dur}s`} repeatCount="indefinite" path={`M${320 + r} 120 A${r} ${ry} 0 1 1 ${320 - r} 120 A${r} ${ry} 0 1 1 ${320 + r} 120`} />
            </circle>
            <text x={320 + r - 10} y={120 - ry - 6} fill={i === 0 ? '#7FE6BE' : '#EFFFF8'} fontFamily="JetBrains Mono" fontSize="11" textAnchor="end">{p.label}</text>
          </g>
        )
      })}
    </svg>
  )
}

export function PlanetRender({ caption }: { caption: string }) {
  return (
    <div style={{ position: 'relative', height: 210, overflow: 'hidden' }}>
      <div aria-hidden="true" style={{ position: 'absolute', right: -90, bottom: -150, width: 340, height: 340, borderRadius: '50%', background: 'radial-gradient(circle at 30% 28%, #6E8F84 0%, #2E4A41 40%, #0B1714 75%)', boxShadow: 'inset 18px 10px 40px rgba(168,245,216,.35), 0 0 40px rgba(127,230,190,.25)', border: '1.5px solid rgba(168,245,216,.55)' }} />
      <span style={{ position: 'absolute', left: 0, top: 0, fontSize: 11, letterSpacing: '.12em', color: 'var(--mint-soft)' }}>TARGET RENDER</span>
      <span style={{ position: 'absolute', left: 0, top: 20, fontSize: 11, color: 'var(--dim)', maxWidth: '60%' }}>{caption}</span>
    </div>
  )
}

/* Light curve with Raw / Cleaned / Folded tabs. Paths are resampled to the same point count,
   so switching tabs morphs the line instead of jumping. */
type View = 'raw' | 'clean' | 'fold'
export function LightCurve({ plots, period }: { plots: PlotData | null | undefined; period: number | null }) {
  const [view, setView] = useState<View>('fold')
  const W = 1200, H = 300, N = 320
  const paths = useMemo(() => {
    if (!plots) return null
    const foldRange = yRangeOf(plots.fold_flux, plots.model_flux)
    return {
      raw: curvePath(plots.raw_time, plots.raw_flux, W, H, N),
      clean: curvePath(plots.clean_time, plots.clean_flux, W, H, N),
      fold: curvePath(plots.fold_phase, plots.fold_flux, W, H, N, 12, foldRange),
      model: curvePath(plots.model_phase, plots.model_flux, W, H, N, 12, foldRange),
    }
  }, [plots])
  const flat = useMemo(() => { let d = ''; for (let i = 0; i < N; i++) d += (i ? 'L' : 'M') + (12 + (i / (N - 1)) * (W - 24)).toFixed(1) + ' ' + H / 2; return d }, [])
  const caps: Record<View, string> = {
    raw: 'Raw light curve from MAST: starspots and drift on top of the transits.',
    clean: 'After Shodhana: the star is flattened and every transit keeps its depth.',
    fold: `All transits stacked on one period${period ? ` (${period.toFixed(4)} d)` : ''}, with the fitted model in amber.`,
  }
  const line = paths?.[view] ?? null
  const model = view === 'fold' ? paths?.model ?? flat : flat
  return (
    <div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center', justifyContent: 'space-between' }}>
        <div className="pt"><span className="pt-title">LIGHT CURVE</span></div>
        <div role="tablist" aria-label="Light curve view" className="chips">
          {(['raw', 'clean', 'fold'] as View[]).map((k) => (
            <button key={k} role="tab" aria-selected={view === k} className={`chip-btn ${view === k ? 'on' : ''}`} onClick={() => setView(k)}>
              {k === 'raw' ? 'RAW' : k === 'clean' ? 'CLEANED' : 'FOLDED'}
            </button>
          ))}
        </div>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${view} light curve`} style={{ width: '100%', height: 'auto', display: 'block', marginTop: 14 }}>
        <rect width={W} height={H} fill="#000" stroke="rgba(127,230,190,.25)" />
        <path d="M0 75H1200M0 150H1200M0 225H1200M300 0V300M600 0V300M900 0V300" stroke="rgba(127,230,190,.08)" />
        {line ? (
          <>
            <path className="morph" d={line} style={{ d: `path('${line}')` } as React.CSSProperties} fill="none" stroke="#7FE6BE" strokeWidth="1.6" />
            <path className="morph" d={model} style={{ d: `path('${model}')` } as React.CSSProperties} fill="none" stroke="#FFE6B0" strokeWidth="2.4" opacity={view === 'fold' && paths?.model ? 1 : 0} />
          </>
        ) : (
          <text x={W / 2} y={H / 2} textAnchor="middle" fill="#5FA88C" fontFamily="JetBrains Mono" fontSize="16">
            {plots ? 'No data for this view' : 'Plot data not available for this candidate'}
          </text>
        )}
      </svg>
      <p style={{ fontSize: 13, color: 'var(--mint-soft)', margin: '12px 0 0', lineHeight: 1.6 }}>{caps[view]}</p>
    </div>
  )
}

/** Small folded-curve preview, morphs between candidates. */
export function MiniFold({ plots }: { plots: PlotData | null | undefined }) {
  const d = plots ? curvePath(plots.fold_phase, plots.fold_flux, 300, 120, 140, 8, yRangeOf(plots.fold_flux, plots.model_flux)) : null
  return (
    <svg viewBox="0 0 300 120" role="img" aria-label="Folded light curve" style={{ width: '100%', height: 'auto', display: 'block', marginTop: 16 }}>
      <rect width="300" height="120" fill="#000" stroke="rgba(127,230,190,.25)" />
      <path d="M0 40H300M0 80H300M75 0V120M150 0V120M225 0V120" stroke="rgba(127,230,190,.08)" />
      {d ? <path className="morph" d={d} style={{ d: `path('${d}')` } as React.CSSProperties} fill="none" stroke="#7FE6BE" strokeWidth="1.3" />
        : <text x="150" y="64" textAnchor="middle" fill="#5FA88C" fontFamily="JetBrains Mono" fontSize="11">{plots === undefined ? 'loading…' : 'no plot data'}</text>}
    </svg>
  )
}
