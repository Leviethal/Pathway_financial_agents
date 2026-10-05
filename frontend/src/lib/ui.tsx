'use client';

/* Pathway design system — enterprise-dark.
 * One platform, three co-equal products. Idiom: Datadog / Linear / Vercel
 * dashboards with Stripe-grade restraint. Calm near-black canvas, hairline
 * borders, soft elevation, a single neutral brand accent (indigo) for
 * platform chrome, and three distinct product identity hues (sky / amber /
 * rose) that each product owns end-to-end — landing card → dashboard.
 * Fonts: Manrope (display) · DM Sans (body) · DM Mono (labels/numerics). */

import { ReactNode, CSSProperties, useState, useRef, useEffect } from 'react';
import Link from 'next/link';
import { ArrowLeft, Play, Square, RefreshCw, Trash2, Activity, Cpu, ShieldAlert, LucideIcon } from 'lucide-react';

export const MONO = "'DM Mono', ui-monospace, 'SF Mono', monospace";
export const DISPLAY = "'Manrope', system-ui, sans-serif";
export const BODY = "'DM Sans', system-ui, sans-serif";

/* ------------------------------------------------------------------ *
 * Palette — cooler, deeper, more neutral than before. The single lime
 * accent is retired in favour of an indigo brand + per-product hues.
 * ------------------------------------------------------------------ */
export const C = {
  bg: '#0a0c10',
  panel: '#10131a',
  panelHi: '#141821',
  panelAlt: '#0d1016',
  border: '#1c222c',
  borderHi: '#2a323f',
  line: '#171c24',
  text: '#f2f5f9',
  dim: '#9ba6b4',
  faint: '#616c7d',
  /* brand (platform chrome, primary CTAs) */
  accent: '#7c8cff',
  accentDim: '#5e6ee0',
  accentInk: '#0a0b1a',
  /* semantic */
  up: '#46d39a',
  down: '#f4738a',
  warn: '#f0b35b',
  info: '#5bb8f5',
  violet: '#b49cff',
};

/* Product identity — the single source of truth shared by the landing
 * grid and every dashboard header. `code` is the internal phase label. */
export interface Product {
  code: 'P1' | 'P2' | 'P3';
  href: string;
  statusKey: 'p1' | 'p2' | 'p3';
  icon: LucideIcon;
  hue: string;          // identity color
  kicker: string;       // category eyebrow
  title: string;        // product name
  tagline: string;      // one-line value prop (landing card)
  blurb: string;        // supporting sentence
}

export const PRODUCTS: Product[] = [
  {
    code: 'P1', href: '/streaming-intelligence', statusKey: 'p1', icon: Activity,
    hue: '#5bb8f5', kicker: 'Trading signals', title: 'Streaming Intelligence',
    tagline: 'Market signals, the instant the market moves.',
    blurb: 'Live multi-horizon scoring across every asset, with a confidence read on every call.',
  },
  {
    code: 'P2', href: '/fraud-engine-mvp', statusKey: 'p2', icon: Cpu,
    hue: '#f0b35b', kicker: 'Fraud detection', title: 'Fraud Engine',
    tagline: 'Every transaction scored before it settles.',
    blurb: 'Real-time risk scoring that opens cases and drafts reports automatically.',
  },
  {
    code: 'P3', href: '/fraud-shield', statusKey: 'p3', icon: ShieldAlert,
    hue: '#f4738a', kicker: 'AML monitoring', title: 'Fraud Shield',
    tagline: 'Sanctions, structuring and network risk — caught in flight.',
    blurb: 'Screen every payment against global watchlists and trace the money graph.',
  },
];

/** Calm enterprise canvas — a faint cool vignette, no neon glow. */
export const PAGE_BG =
  'radial-gradient(1100px 620px at 50% -12%, #11161f 0%, transparent 60%), #090b0f';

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

export function LiveDot({ on, size = 7, color }: { on: boolean; size?: number; color?: string }) {
  const c = color ?? C.up;
  return (
    <span className="relative inline-flex shrink-0" style={{ width: size, height: size }}>
      {on && (
        <span className="animate-ping absolute inline-flex h-full w-full rounded-full opacity-60" style={{ background: c }} />
      )}
      <span
        className="relative inline-flex rounded-full"
        style={{ width: size, height: size, background: on ? c : C.faint, boxShadow: on ? `0 0 10px ${c}99` : 'none' }}
      />
    </span>
  );
}

/** Small transport pill: shows whether data is arriving by live push
 *  (WebSocket/SSE connected) or falling back to polling. */
export function LiveBadge({ streaming, accent }: { streaming: boolean; accent: string }) {
  const color = streaming ? accent : C.faint;
  return (
    <span
      className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[9px] tracking-[0.12em]"
      style={{ fontFamily: MONO, color, background: `${color}14`, border: `1px solid ${color}33` }}
      title={streaming ? 'Streaming over live connection' : 'Live connection down — polling'}
    >
      <LiveDot on={streaming} size={5} color={accent} />
      {streaming ? 'STREAM' : 'POLLING'}
    </span>
  );
}

/** Destructive 'reset simulation' control with a two-click confirm.
 *  First click arms ("Confirm reset" for 4s); second click fires. */
export function ResetButton({ onReset, busy }: { onReset: () => void; busy?: boolean }) {
  const [armed, setArmed] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);

  const click = () => {
    if (busy) return;
    if (!armed) {
      setArmed(true);
      timer.current = setTimeout(() => setArmed(false), 4000);
      return;
    }
    if (timer.current) clearTimeout(timer.current);
    setArmed(false);
    onReset();
  };

  const col = armed ? C.down : C.faint;
  return (
    <button
      onClick={click}
      disabled={busy}
      title="Delete this engine's state / model artifacts and start fresh"
      className="flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11px] font-medium transition-colors disabled:opacity-50"
      style={{ fontFamily: MONO, color: col, background: `${col}14`, border: `1px solid ${col}33` }}
    >
      <Trash2 className="w-3 h-3" />
      {busy ? 'RESETTING…' : armed ? 'CONFIRM RESET' : 'RESET'}
    </button>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-screen" style={{ background: PAGE_BG, color: C.text, fontFamily: BODY }}>
      {children}
    </div>
  );
}

/** Brand mark — the Pathway monogram, used in nav and dashboard headers. */
export function Brand({ size = 26 }: { size?: number }) {
  return (
    <span
      className="inline-grid place-items-center rounded-[7px] shrink-0"
      style={{
        width: size, height: size,
        background: `linear-gradient(145deg, ${C.accent}, ${C.accentDim})`,
        boxShadow: `0 2px 10px ${C.accent}40, inset 0 1px 0 rgba(255,255,255,0.18)`,
      }}
    >
      <svg width={size * 0.56} height={size * 0.56} viewBox="0 0 24 24" fill="none">
        <path d="M5 19 L12 5 L19 19" stroke={C.accentInk} strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="12" cy="13.5" r="1.9" fill={C.accentInk} />
      </svg>
    </span>
  );
}

/** Sticky product header: back, product mark, title, live state, actions. */
export function TopBar({
  title, accent, icon, on, loading, onStart, onStop, onRefresh, extra, code,
}: {
  title: string; accent: string; icon: ReactNode; on: boolean; loading?: boolean;
  onStart: () => void; onStop: () => void; onRefresh: () => void; extra?: ReactNode; code?: string;
}) {
  return (
    <header
      className="sticky top-0 z-40 backdrop-blur-xl"
      style={{ borderBottom: `1px solid ${C.border}`, background: 'rgba(9,11,15,0.78)' }}
    >
      {/* product identity hairline */}
      <span className="block h-px w-full" style={{ background: `linear-gradient(90deg, ${accent}, transparent 70%)` }} />
      <div className="max-w-[1320px] mx-auto flex items-center justify-between px-6 md:px-10 h-[58px]">
        <div className="flex items-center gap-3 min-w-0">
          <Link
            href="/"
            className="transition-colors shrink-0 -ml-1 p-1.5 rounded-md"
            style={{ color: C.faint }}
            onMouseEnter={(e) => (e.currentTarget.style.color = C.text)}
            onMouseLeave={(e) => (e.currentTarget.style.color = C.faint)}
          >
            <ArrowLeft className="w-4 h-4" />
          </Link>
          <div
            className="w-8 h-8 rounded-[9px] flex items-center justify-center shrink-0"
            style={{ background: `${accent}18`, border: `1px solid ${accent}33` }}
          >
            {icon}
          </div>
          <div className="flex flex-col min-w-0 leading-tight">
            <div className="flex items-center gap-2">
              <span className="text-[15px] font-bold tracking-[-0.01em] truncate" style={{ fontFamily: DISPLAY }}>
                {title}
              </span>
              {code && (
                <span className="text-[9px] px-1.5 py-0.5 rounded" style={{ fontFamily: MONO, color: accent, background: `${accent}14`, border: `1px solid ${accent}2e` }}>
                  {code}
                </span>
              )}
            </div>
            <span className="flex items-center gap-1.5 mt-0.5">
              <LiveDot on={on} size={6} color={accent} />
              <span className="text-[9px] tracking-[0.14em] font-medium" style={{ fontFamily: MONO, color: on ? accent : C.faint }}>
                {on ? 'LIVE' : 'OFFLINE'}
              </span>
            </span>
          </div>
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
              style={{ background: accent, color: C.accentInk, fontFamily: MONO, boxShadow: `0 4px 18px ${accent}2e` }}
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
  return <main className="max-w-[1320px] mx-auto px-6 md:px-10 py-8 space-y-7">{children}</main>;
}

/** Eyebrow + heading + optional right-side count. */
export function SectionHead({ eyebrow, title, right, accent }: { eyebrow: string; title: string; right?: ReactNode; accent?: string }) {
  return (
    <div className="flex items-end justify-between mb-3.5">
      <div>
        <p className="text-[10px] tracking-[0.16em] uppercase mb-1.5 flex items-center gap-2" style={{ fontFamily: MONO, color: C.faint }}>
          {accent && <span className="inline-block w-5 h-px" style={{ background: accent }} />}
          {eyebrow}
        </p>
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
      style={{ minHeight: 118, background: C.panel, border: `1px solid ${C.border}` }}
    >
      <span className="text-[9px] tracking-[0.14em] uppercase" style={{ fontFamily: MONO, color: C.faint }}>{label}</span>
      <strong className="text-[28px] leading-none font-extrabold tracking-[-0.045em]" style={{ fontFamily: DISPLAY, color: color ?? C.text }}>
        {value}
      </strong>
      {sub && <small className="text-[10px] mt-auto relative z-10" style={{ color: C.faint }}>{sub}</small>}
      {trend && trend.length > 1 && (
        <div className="absolute bottom-0 right-0 left-0 opacity-55" style={{ pointerEvents: 'none' }}>
          <Sparkline values={trend} height={34} color={color ?? C.accent} fill />
        </div>
      )}
    </div>
  );
}

/** Benchmark tile for an animated metric converging toward a target.
 *  `display` is the live-animated numeral (already formatted); `target` is the
 *  goal shown beneath, and `progress` (0..1) fills a thin convergence bar. */
export function TargetStat({
  label, display, target, progress, color,
}: {
  label: string; display: string; target: string; progress: number; color?: string;
}) {
  const col = color ?? C.accent;
  const pct = Math.max(0, Math.min(100, Math.round(progress * 100)));
  return (
    <div
      className="relative rounded-xl p-[18px] flex flex-col gap-2 overflow-hidden"
      style={{ minHeight: 118, background: C.panel, border: `1px solid ${C.border}` }}
    >
      <span className="text-[9px] tracking-[0.14em] uppercase" style={{ fontFamily: MONO, color: C.faint }}>{label}</span>
      <strong className="text-[28px] leading-none font-extrabold tracking-[-0.045em] tabular-nums" style={{ fontFamily: DISPLAY, color: col }}>
        {display}
      </strong>
      <div className="mt-auto flex items-center justify-between gap-2">
        <div className="flex-1 rounded-full overflow-hidden" style={{ height: 3, background: C.line }}>
          <div className="h-full rounded-full transition-[width] duration-300" style={{ width: `${pct}%`, background: col }} />
        </div>
        <small className="text-[9px] tabular-nums" style={{ fontFamily: MONO, color: C.faint }}>target {target}</small>
      </div>
    </div>
  );
}

/* ---- Performance benchmarks ------------------------------------------- *
 * Polished target figures (from the deck). On the dashboard they grow toward
 * their value as real data streams in (useApproach driven by useGrowthProgress).
 * Shared by all three dashboards. `from` > `target` sets the animation start
 * (lower-is-better descends); only the numeral is shown — no target caption. */
export interface Benchmark {
  label: string;
  target: number;
  from?: number;
  fmt: (v: number) => string;
}

/** One benchmark row: label + animated numeral (value supplied by parent,
 *  which runs the count-up hook so hooks stay unconditional). */
export function BenchRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between py-2 text-[12px]" style={{ color: C.dim }}>
      <span>{label}</span>
      <b className="text-[13px] font-semibold tabular-nums" style={{ fontFamily: MONO, color: C.text }}>{value}</b>
    </div>
  );
}

/** A titled list of benchmark rows. */
export function BenchmarkList({ title, children }: { title: string; children: ReactNode }) {
  return (
    <>
      <p className="text-[9px] tracking-[0.14em] uppercase mb-1" style={{ fontFamily: MONO, color: C.faint }}>{title}</p>
      <div className="flex flex-col" style={{ borderTop: `1px solid ${C.line}` }}>{children}</div>
    </>
  );
}

/** Inline SVG sparkline — the signature trend motif. */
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
              <stop offset="0%" stopColor={color} stopOpacity="0.26" />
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

/** Key/value list inside a panel. */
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
        style={{ background: accent, color: C.accentInk, fontFamily: MONO, boxShadow: `0 4px 18px ${accent}2e` }}
      >
        <Play className="w-3.5 h-3.5" fill="currentColor" /> START
      </button>
    </Card>
  );
}

/** Dashboard-local hero: oversized live verdict + inline trend, product-tinted. */
export function HeroVerdict({
  accent, kicker, verdict, meta, note, series, seriesLabel, scale,
}: {
  accent: string; kicker: string; verdict: ReactNode; meta?: ReactNode; note?: ReactNode;
  series: number[]; seriesLabel: string; scale: [string, string, string];
}) {
  return (
    <Card glow={accent} className="p-6 md:p-7 overflow-hidden" style={{ background: `linear-gradient(130deg, ${accent}0a, transparent 55%), ${C.panel}` }}>
      <div className="grid grid-cols-1 lg:grid-cols-[1fr_1.1fr] gap-8 items-center">
        <div>
          <p className="text-[10px] tracking-[0.18em] uppercase mb-3 flex items-center gap-2" style={{ fontFamily: MONO, color: C.faint }}>
            <span className="inline-block w-5 h-px" style={{ background: accent }} />{kicker}
          </p>
          <div className="flex items-end gap-4 mb-3 flex-wrap">
            <h2 className="text-[clamp(38px,5vw,56px)] font-extrabold leading-[0.92] tracking-[-0.05em]" style={{ fontFamily: DISPLAY }}>
              {verdict}
            </h2>
            {meta && <span className="mb-1.5 text-[13px]" style={{ color: C.dim }}>{meta}</span>}
          </div>
          {note}
        </div>
        <div className="rounded-xl p-4" style={{ background: C.panelAlt, border: `1px solid ${C.border}` }}>
          <p className="text-[9px] tracking-[0.14em] uppercase mb-1" style={{ fontFamily: MONO, color: C.faint }}>{seriesLabel}</p>
          <Sparkline values={series} height={92} color={accent} fill strokeWidth={2} />
          <div className="flex justify-between text-[8px] tracking-[0.1em]" style={{ fontFamily: MONO, color: C.faint }}>
            <span>{scale[0]}</span><span>{scale[1]}</span><span>{scale[2]}</span>
          </div>
        </div>
      </div>
    </Card>
  );
}

export function Footer() {
  return (
    <footer className="max-w-[1320px] mx-auto px-6 md:px-10 py-6 flex items-center justify-between" style={{ borderTop: `1px solid ${C.border}` }}>
      <span className="flex items-center gap-2 text-[10px] tracking-[0.08em]" style={{ fontFamily: MONO, color: C.faint }}>
        <Brand size={16} /> PATHWAY · STREAMING FINANCIAL INTELLIGENCE
      </span>
      <span className="text-[10px] tracking-[0.08em]" style={{ fontFamily: MONO, color: C.faint }}>© 2026 Pathway Intelligence</span>
    </footer>
  );
}
