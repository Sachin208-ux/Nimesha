import type { CSSProperties, ReactNode } from 'react'
import { NavLink, Link } from 'react-router-dom'
import { api } from '../api/client'
import { useApi } from '../hooks/useApi'
import { verdictClass, verdictLabel } from '../api/adapters'
import type { Verdict } from '../api/types'

export function Logo() {
  return (
    <svg width="36" height="36" viewBox="0 0 36 36" aria-hidden="true">
      <circle cx="18" cy="18" r="16" fill="none" stroke="#7FE6BE" />
      <path d="M18 0V8M18 28V36M0 18H8M28 18H36" stroke="#7FE6BE" />
      <circle cx="18" cy="18" r="5" fill="#FFE6B0" />
      <circle cx="21" cy="17" r="1.8" fill="#000" />
    </svg>
  )
}

export function Nav() {
  // The badge reflects /healthz, polled every 15 s. No hard-coded "online".
  const { data, error } = useApi(() => api.healthz(), [])
  const ok = data?.status === 'ok' && !error
  const link = (to: string, label: string, end = false) => (
    <NavLink to={to} end={end} className={({ isActive }) => (isActive ? 'active' : '')}>{label}</NavLink>
  )
  return (
    <nav className="nav boot">
      <Link to="/" className="brand">
        <Logo />
        <span style={{ display: 'flex', flexDirection: 'column', lineHeight: 1.1 }}>
          <span className="brand-name">NIMESHA</span>
          <span className="brand-sub">VYOMNETRA // COMMAND DECK</span>
        </span>
      </Link>
      <div className="nav-links">
        {link('/mission', 'MISSION')}
        {link('/candidates', 'CANDIDATES')}
        {link('/drishti', 'DRISHTI')}
        {link('/pramana', 'PRAMANA')}
        <span className="badge" style={{ color: data == null && !error ? 'var(--dim)' : ok ? 'var(--mint)' : 'var(--alert)' }}>
          <span className={`dot ${ok ? 'blink' : ''}`} style={{ background: data == null && !error ? 'var(--dim)' : ok ? 'var(--mint)' : 'var(--alert)' }} />
          {data == null && !error ? 'API · CHECKING' : ok ? 'API · ONLINE' : 'API · OFFLINE'}
        </span>
      </div>
    </nav>
  )
}

export function DemoBanner() {
  if (!api.useMock) return null
  return (
    <div style={{ background: '#FFE6B0', color: '#1a1200', textAlign: 'center', fontSize: 11, letterSpacing: '.2em', padding: '6px 10px' }}>
      DEMO DATA MODE · VITE_USE_MOCK=true · NOT CONNECTED TO THE BACKEND
    </div>
  )
}

export function PageHeader({ crumb, title, sub, right }: { crumb: ReactNode; title: string; sub: string; right?: ReactNode }) {
  return (
    <div className="ph boot" style={{ animationDelay: '.1s' }}>
      <div>
        <div className="crumb"><Link to="/">COMMAND DECK</Link> / {crumb}</div>
        <h1>{title}</h1>
        <p>{sub}</p>
      </div>
      {right}
    </div>
  )
}

export function Panel({ title, right, children, style, className = '', innerStyle }: {
  title?: string; right?: ReactNode; children: ReactNode; style?: CSSProperties; className?: string; innerStyle?: CSSProperties
}) {
  return (
    <div className={`hf ${className}`} style={style}>
      <div className="hi" style={innerStyle}>
        {title && (
          <div className="pt">
            <span className="pt-title">{title}</span>
            {right != null && <span className="pt-right">{right}</span>}
          </div>
        )}
        {children}
      </div>
    </div>
  )
}

/** Shows a value, or a shimmer while it loads / when the API has no value yet. */
export function V({ v, w = 60, suffix = '' }: { v: ReactNode | null | undefined; w?: number; suffix?: string }) {
  if (v == null || v === '') return <span className="sk" style={{ width: w }} aria-label="not available yet" />
  return <>{v}{suffix}</>
}

export function VerdictChip({ v }: { v: Verdict }) {
  return <span className={`chip ${verdictClass(v)}`}>{verdictLabel(v)}</span>
}

export function ErrorBox({ msg, onRetry }: { msg: string; onRetry?: () => void }) {
  return (
    <div className="error" role="alert">
      Could not reach the API: {msg}
      {onRetry && <> · <button className="btn danger" style={{ minHeight: 32, padding: '4px 10px', marginLeft: 8 }} onClick={onRetry}>RETRY</button></>}
    </div>
  )
}

export function Footer({ note }: { note: string }) {
  return (
    <div className="footer">
      <span>NIMESHA · TEAM VYOMNETRA · STARFORGE, BMSITM · SW-3</span>
      <span>{note}</span>
    </div>
  )
}

export function Spinner({ color = '#FFE6B0' }: { color?: string }) {
  return (
    <svg className="spin" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="2.4" aria-hidden="true">
      <path d="M12 3a9 9 0 1 1-9 9" />
    </svg>
  )
}

/** Deterministic pseudo-random, for decorative star fields only. */
export function rnd(i: number) {
  const x = Math.sin(i * 12.9898 + 78.233) * 43758.5453
  return x - Math.floor(x)
}
export function dotsPath(seed: number, n: number, w: number, h: number, size: number) {
  let d = ''
  for (let i = 0; i < n; i++) {
    const x = rnd(seed + i) * w, y = rnd(seed + i + 777) * h, s = size * (0.4 + rnd(seed + i * 5))
    d += `M${(x - s).toFixed(1)} ${y.toFixed(1)}a${s.toFixed(2)} ${s.toFixed(2)} 0 1 0 ${(2 * s).toFixed(2)} 0a${s.toFixed(2)} ${s.toFixed(2)} 0 1 0 ${(-2 * s).toFixed(2)} 0`
  }
  return d
}
