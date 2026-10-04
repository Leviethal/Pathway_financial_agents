'use client';

/* Pathway design system — modern, dense dashboard idiom.
 * Layout reference: P1/frontend (hero + stat grid + entity cards + KV panels,
 * all on one scroll, no tabs). Finish level: Linear / Vercel-grade —
 * refined spacing, soft depth, sparklines, one lime accent.
 * Fonts: Manrope (display) · DM Sans (body) · DM Mono (labels/numerics). */

import { ReactNode, CSSProperties } from 'react';
import Link from 'next/link';
import { ArrowLeft, Play, Square, RefreshCw } from 'lucide-react';

export const MONO = "'DM Mono', ui-monospace, 'SF Mono', monospace";
export const DISPLAY = "'Manrope', system-ui, sans-serif";
export const BODY = "'DM Sans', system-ui, sans-serif";

export const C = {
  bg: '#0c1118',
  panel: '#111923',
  panelHi: '#141e29',
  border: '#232e3b',
  borderHi: '#334152',
  line: '#1d2630',
  text: '#eef2f7',
  dim: '#9aa7b5',
  faint: '#6b7889',
  accent: '#c2f06c',
  accentDim: '#9fc855',
  up: '#b9e989',
  down: '#ff8f84',
  warn: '#f7c56f',
  info: '#7dc6fa',
  violet: '#c2adff',
};

/** Soft radial glow background. */
export const PAGE_BG =
  'radial-gradient(1200px 520px at 72% -8%, #18283a 0%, transparent 55%), radial-gradient(900px 500px at 8% 0%, #121b26 0%, transparent 50%), #0b1017';

/* ------------------------------------------------------------------ *
 * Value formatting — keep raw timestamps/epochs/long floats out of the UI.
 * ------------------------------------------------------------------ */

/** Any timestamp-ish value → "HH:MM:SS". Accepts ISO strings (incl.
 *  nanosecond precision), epoch ms, or Date; returns '—' if unparseable. */
export function toTime(v: unknown): string {
  if (v == null || v === '') return '—';
  let d: Date;
  if (v instanceof Date) d = v;
  else if (typeof v === 'number') d = new Date(v < 1e12 ? v * 1000 : v);
  else {
    const s = String(v).trim();
    // pure epoch (seconds or ms), possibly with trailing fractional
    if (/^\d{10,}(\.\d+)?$/.test(s)) {
      const n = Number(s);
      d = new Date(n < 1e12 ? n * 1000 : n);
    } else {
      // trim sub-millisecond precision ("…53.493000000+0000") JS can't parse
      d = new Date(s.replace(/(\.\d{3})\d+/, '$1'));
    }
  }
  return Number.isNaN(d.getTime()) ? '—' : d.toLocaleTimeString();
}

/** Column keys that denote a timestamp — covers `*_time`, `*_at`,
 *  `window_start/end`, `*_date`, `timestamp`, `ts`, `event_time*`. */
const TIME_KEYS = /(^|_)(time|timestamp|ts|date|_at|start|end)$|_time_ms$|event_time|_at$/i;
/** Internal pipeline noise columns no analyst needs to see. */
const HIDDEN_KEYS = /^(time|diff|feature_state_id)$/i;

export const isHiddenKey = (k: string) => HIDDEN_KEYS.test(k);

/** Does a *value* look like a timestamp? ISO date-time or a bare 13-digit
 *  epoch-ms. (Short ints like counts are deliberately NOT matched.) */
function looksLikeTimestamp(v: unknown): boolean {
  if (typeof v === 'number') return v >= 1e12;
  if (typeof v !== 'string') return false;
  const s = v.trim();
  return /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}/.test(s) || /^\d{13}(\.\d+)?$/.test(s);
}

/** Format an arbitrary cell value for display: timestamps → HH:MM:SS
 *  (by key name OR value shape), long/ugly floats → 3 dp, else string. */
export function fmtVal(key: string, v: unknown): string {
  if (v == null || v === '') return '—';
  if (TIME_KEYS.test(key) || looksLikeTimestamp(v)) return toTime(v);
  const n = Number(v);
  if (typeof v === 'string' && v !== '' && Number.isFinite(n)) {
    // long/odd floats (e.g. "0.020000000000000004") → 3 dp; keep ints as-is
    if (!Number.isInteger(n) && Math.abs(n) < 1e9) return n.toFixed(3);
  }
  return String(v);
}

/* ------------------------------------------------------------------ */

export function LiveDot({ on, size = 7 }: { on: boolean; size?: number }) {
  return (
    <span className="relative inline-flex shrink-0" style={{ width: size, height: size }}>
      {on && (
        <span className="animate-ping absolute inline-flex h-full w-full rounded-full opacity-60" style={{ background: C.accent }} />
      )}
      <span
        className="relative inline-flex rounded-full"
        style={{ width: size, height: size, background: on ? C.accent : C.faint, boxShadow: on ? `0 0 10px ${C.accent}88` : 'none' }}
      />
    </span>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-screen" style={{ background: PAGE_BG, color: C.text, fontFamily: BODY }}>
      {children}
    </div>
  );
}

/** Sticky product header: back, mark, title, live state, actions. */
export function TopBar({
  title, accent, icon, on, loading, onStart, onStop, onRefresh, extra,
}: {
  title: string; accent: string; icon: ReactNode; on: boolean; loading?: boolean;
  onStart: () => void; onStop: () => void; onRefresh: () => void; extra?: ReactNode;
}) {
  return (
    <header
      className="sticky top-0 z-40 backdrop-blur-xl"
      style={{ borderBottom: `1px solid ${C.border}`, background: 'rgba(11,16,23,0.72)' }}
    >
      <div className="max-w-[1320px] mx-auto flex items-center justify-between px-6 md:px-10 h-[56px]">
        <div className="flex items-center gap-3 min-w-0">
          <Link
            href="/"
            className="transition-colors shrink-0 -ml-1 p-1 rounded-md"
            style={{ color: C.faint }}
            onMouseEnter={(e) => (e.currentTarget.style.color = C.text)}
            onMouseLeave={(e) => (e.currentTarget.style.color = C.faint)}
          >
            <ArrowLeft className="w-4 h-4" />
          </Link>
          <div
            className="w-7 h-7 rounded-lg flex items-center justify-center shrink-0"
            style={{ background: `${accent}1a`, border: `1px solid ${accent}2e` }}
          >
            {icon}
          </div>
          <span className="text-[15px] font-bold tracking-[-0.01em] truncate" style={{ fontFamily: DISPLAY }}>
            {title}
          </span>
          <span className="flex items-center gap-2 pl-3 ml-1" style={{ borderLeft: `1px solid ${C.border}` }}>
            <LiveDot on={on} size={7} />
            <span className="text-[10px] tracking-[0.1em] font-medium" style={{ fontFamily: MONO, color: on ? C.accent : C.faint }}>
              {on ? 'LIVE' : 'OFFLINE'}
            </span>
          </span>
          {extra}
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={onRefresh}
            className="p-2 rounded-lg transition-colors"
            style={{ color: C.faint }}
            onMouseEnter={(e) => (e.currentTarget.style.color = C.text)}
            onMouseLeave={(e) => (e.currentTarget.style.color = C.faint)}
            aria-label="Refresh"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
          {on ? (
            <button
              onClick={onStop}
              disabled={loading}
              className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-[12px] font-medium transition-colors disabled:opacity-50"
              style={{ background: C.panel, color: C.dim, border: `1px solid ${C.borderHi}`, fontFamily: MONO }}
              onMouseEnter={(e) => (e.currentTarget.style.borderColor = C.down)}
              onMouseLeave={(e) => (e.currentTarget.style.borderColor = C.borderHi)}
            >
              <Square className="w-3 h-3" /> STOP
            </button>
          ) : (
            <button
              onClick={onStart}
              disabled={loading}
              className="flex items-center gap-1.5 px-4 py-1.5 rounded-lg text-[12px] font-bold transition-all disabled:opacity-50 hover:brightness-110"
              style={{ background: accent, color: '#0c1500', fontFamily: MONO, boxShadow: `0 4px 18px ${accent}33` }}
            >
              <Play className="w-3 h-3" fill="currentColor" /> START
            </button>
          )}
        </div>
      </div>
    </header>
  );
}

export function Main({ children }: { children: ReactNode }) {
  return <main className="max-w-[1320px] mx-auto px-6 md:px-10 py-8 space-y-6">{children}</main>;
}

/** Eyebrow + heading + optional right-side count. */
export function SectionHead({ eyebrow, title, right }: { eyebrow: string; title: string; right?: ReactNode }) {
  return (
    <div className="flex items-end justify-between mb-3.5">
      <div>
        <p className="text-[10px] tracking-[0.14em] uppercase mb-1.5" style={{ fontFamily: MONO, color: C.faint }}>{eyebrow}</p>
        <h3 className="text-[17px] font-bold tracking-[-0.01em] leading-none" style={{ fontFamily: DISPLAY }}>{title}</h3>
      </div>
      {right != null && (
        <span className="text-[10px] tracking-[0.1em]" style={{ fontFamily: MONO, color: C.faint }}>{right}</span>
      )}
    </div>
  );
}

/** KPI tile. `accent` tints the numeral; `trend` draws a mini sparkline. */
export function Stat({
  label, value, sub, color, trend,
}: {
  label: string; value: string | number; sub?: string; color?: string; trend?: number[];
}) {
  return (
    <div
      className="relative rounded-xl p-[18px] flex flex-col gap-2 overflow-hidden"
      style={{ minHeight: 116, background: C.panel, border: `1px solid ${C.border}` }}
    >
      <span className="text-[9px] tracking-[0.13em] uppercase" style={{ fontFamily: MONO, color: C.faint }}>{label}</span>
      <strong className="text-[27px] leading-none font-extrabold tracking-[-0.045em]" style={{ fontFamily: DISPLAY, color: color ?? C.text }}>
        {value}
      </strong>
      {sub && <small className="text-[10px] mt-auto" style={{ color: C.faint }}>{sub}</small>}
      {trend && trend.length > 1 && (
        <div className="absolute bottom-0 right-0 left-0 opacity-60" style={{ pointerEvents: 'none' }}>
          <Sparkline values={trend} height={34} color={color ?? C.accent} fill />
        </div>
      )}
    </div>
  );
}

/** Inline SVG sparkline — the signature trend motif from P1/frontend. */
export function Sparkline({
  values, height = 60, color = C.accent, fill = false, strokeWidth = 2,
}: {
  values: number[]; height?: number; color?: string; fill?: boolean; strokeWidth?: number;
}) {
  const W = 300;
  const pts = values.filter((v) => Number.isFinite(v));
  if (pts.length < 2) {
    return (
      <div className="grid place-items-center text-[11px]" style={{ height, color: C.faint }}>
        Waiting for stream…
      </div>
    );
  }
  const min = Math.min(...pts), max = Math.max(...pts), span = max - min || 1;
  const pad = 4;
  const coords = pts.map((v, i) => {
    const x = (i * W) / Math.max(pts.length - 1, 1);
    const y = height - pad - ((v - min) / span) * (height - pad * 2);
    return [x, y] as const;
  });
  const line = coords.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
  const area = `${line} ${W},${height} 0,${height}`;
  const gid = `g-${color.replace('#', '')}`;
  return (
    <svg viewBox={`0 0 ${W} ${height}`} preserveAspectRatio="none" style={{ width: '100%', height, display: 'block' }}>
      {fill && (
        <>
          <defs>
            <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity="0.28" />
              <stop offset="100%" stopColor={color} stopOpacity="0" />
            </linearGradient>
          </defs>
          <polygon points={area} fill={`url(#${gid})`} />
        </>
      )}
      <polyline points={line} fill="none" stroke={color} strokeWidth={strokeWidth} strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  );
}

/** Card surface. `glow` adds a top accent hairline. */
export function Card({ children, className, style, glow }: { children: ReactNode; className?: string; style?: CSSProperties; glow?: string }) {
  return (
    <div
      className={`relative rounded-xl ${className ?? ''}`}
      style={{ background: C.panel, border: `1px solid ${C.border}`, ...style }}
    >
      {glow && (
        <span
          className="absolute inset-x-0 top-0 h-px rounded-t-xl"
          style={{ background: `linear-gradient(90deg, transparent, ${glow}, transparent)` }}
        />
      )}
      {children}
    </div>
  );
}

/** Panel = Card with a titled header strip. */
export function Panel({ title, right, children, bodyPad = true, glow }: {
  title?: ReactNode; right?: ReactNode; children: ReactNode; bodyPad?: boolean; glow?: string;
}) {
  return (
    <Card glow={glow} className="overflow-hidden">
      {title && (
        <div className="px-5 py-3 flex items-center justify-between" style={{ borderBottom: `1px solid ${C.line}` }}>
          <div className="text-[12px] font-semibold" style={{ color: C.dim }}>{title}</div>
          {right != null && <div className="text-[10px] tracking-[0.08em]" style={{ fontFamily: MONO, color: C.faint }}>{right}</div>}
        </div>
      )}
      <div className={bodyPad ? 'p-5' : ''}>{children}</div>
    </Card>
  );
}

/** Small entity card (e.g. an asset / account) with a label row + body. */
export function EntityCard({ name, tag, tagColor, children }: {
  name: ReactNode; tag?: string; tagColor?: string; children: ReactNode;
}) {
  const col = tagColor ?? C.accent;
  return (
    <Card className="p-4 transition-colors" style={{ background: C.panel }}>
      <div className="flex items-center justify-between">
        <strong className="text-[14px] font-bold" style={{ fontFamily: DISPLAY }}>{name}</strong>
        {tag && (
          <span
            className="text-[8px] tracking-[0.08em] px-2 py-1 rounded-full"
            style={{ fontFamily: MONO, color: col, border: `1px solid ${col}44` }}
          >
            {tag}
          </span>
        )}
      </div>
      {children}
    </Card>
  );
}

/** Key/value list inside a panel (P1 `.learning-list`). */
export function KV({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <div className="flex flex-col">
      {rows.map(([k, v], i) => (
        <div
          key={i}
          className="flex items-center justify-between py-2.5 text-[12px]"
          style={{ borderBottom: i < rows.length - 1 ? `1px solid ${C.line}` : 'none', color: C.dim }}
        >
          <span>{k}</span>
          <b className="text-[12px] font-medium" style={{ fontFamily: MONO, color: C.text }}>{v}</b>
        </div>
      ))}
    </div>
  );
}

/* ---- Dense data table ---- */
export function Table({ cols, children }: { cols: string[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse">
        <thead>
          <tr style={{ borderBottom: `1px solid ${C.border}` }}>
            {cols.map((h, i) => (
              <th key={`${h}-${i}`} className="text-left text-[10px] tracking-[0.1em] uppercase font-semibold px-5 py-2.5 whitespace-nowrap" style={{ fontFamily: MONO, color: C.faint }}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

export function Row({ children }: { children: ReactNode }) {
  return (
    <tr
      className="transition-colors"
      style={{ borderBottom: `1px solid ${C.line}` }}
      onMouseEnter={(e) => (e.currentTarget.style.background = 'rgba(255,255,255,0.022)')}
      onMouseLeave={(e) => (e.currentTarget.style.background = 'transparent')}
    >
      {children}
    </tr>
  );
}

export function Cell({ children, mono, bold, color, align }: {
  children: ReactNode; mono?: boolean; bold?: boolean; color?: string; align?: 'left' | 'right';
}) {
  return (
    <td
      className={`px-5 py-3 text-[12px] whitespace-nowrap ${bold ? 'font-bold' : ''} ${align === 'right' ? 'text-right tabular-nums' : ''}`}
      style={{ fontFamily: mono ? MONO : BODY, color: color ?? C.dim }}
    >
      {children}
    </td>
  );
}

export function Empty({ cols, children }: { cols: number; children: ReactNode }) {
  return (
    <tr>
      <td colSpan={cols} className="px-5 py-12 text-center text-[13px]" style={{ color: C.faint }}>{children}</td>
    </tr>
  );
}

/** Horizontal meter + value. good='low' → green when low (risk); 'high' → green when high (confidence). */
export function Meter({ v, good = 'low' }: { v: number; good?: 'high' | 'low' }) {
  const pct = Math.max(0, Math.min(100, Math.round(v * 100)));
  const sev = good === 'low' ? v : 1 - v;
  const fill = sev >= 0.75 ? C.down : sev >= 0.5 ? C.warn : sev >= 0.25 ? '#eab308' : C.up;
  return (
    <div className="flex items-center gap-2.5">
      <div className="w-16 rounded-full overflow-hidden" style={{ height: 3, background: C.line }}>
        <div className="h-full rounded-full" style={{ width: `${pct}%`, background: fill }} />
      </div>
      <span className="text-[11px] tabular-nums w-10" style={{ fontFamily: MONO, color: fill }}>{v.toFixed(3)}</span>
    </div>
  );
}

/** Verdict pill (ALLOW/FLAG/BLOCK/BUY/SELL…). */
export function Verdict({ v }: { v?: string }) {
  const u = (v ?? '').toUpperCase();
  const map: Record<string, string> = {
    ALLOW: C.up, PASS: C.up, APPROVE: C.up, BUY: C.up, LONG: C.up,
    FLAG: C.warn, REVIEW: C.warn, HOLD: C.warn, DRAFT: C.warn, NEUTRAL: C.faint,
    DECLINE: C.down, BLOCK: C.down, REJECT: C.down, SELL: C.down, SHORT: C.down,
  };
  const color = map[u] ?? C.faint;
  return (
    <span
      className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold tracking-wide"
      style={{ fontFamily: MONO, color, background: `${color}1a`, border: `1px solid ${color}33` }}
    >
      {u || '—'}
    </span>
  );
}

/** Offline CTA block. */
export function OfflineCTA({ label, desc, accent, onStart, loading }: {
  label: string; desc: string; accent: string; onStart: () => void; loading?: boolean;
}) {
  return (
    <Card className="p-12 flex flex-col items-center gap-3 text-center" style={{ background: 'transparent', borderStyle: 'dashed' }}>
      <p className="text-[16px] font-bold" style={{ color: C.dim, fontFamily: DISPLAY }}>{label}</p>
      <p className="text-[13px] max-w-md leading-relaxed" style={{ color: C.faint }}>{desc}</p>
      <button
        onClick={onStart}
        disabled={loading}
        className="mt-1 flex items-center gap-2 px-5 py-2.5 rounded-lg text-[12px] font-bold transition-all disabled:opacity-50 hover:brightness-110"
        style={{ background: accent, color: '#0c1500', fontFamily: MONO, boxShadow: `0 4px 18px ${accent}33` }}
      >
        <Play className="w-3.5 h-3.5" fill="currentColor" /> START
      </button>
    </Card>
  );
}

export function Footer() {
  return (
    <footer className="max-w-[1320px] mx-auto px-6 md:px-10 py-5 flex items-center justify-between" style={{ borderTop: `1px solid ${C.border}` }}>
      <span className="text-[10px] tracking-[0.08em]" style={{ fontFamily: MONO, color: C.faint }}>PATHWAY STREAMING · FAST LOCAL INFERENCE</span>
      <span className="text-[10px] tracking-[0.08em]" style={{ fontFamily: MONO, color: C.faint }}>© 2026 Pathway Intelligence</span>
    </footer>
  );
}
