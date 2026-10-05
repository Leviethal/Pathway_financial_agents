'use client';

/* Real-time transport hooks — push first, polling as a safety net.
 *
 * useLiveStream: connect to a WebSocket (P1) or SSE endpoint (P2/P3) and hand
 * every decoded message to onMessage. On any drop it reconnects with capped
 * exponential backoff; while disconnected the caller's poll keeps the UI warm,
 * so the dashboard never freezes. `connected` reflects live push state.
 */

import { useEffect, useRef, useState, useCallback } from 'react';

const GATEWAY_URL: string = process.env.NEXT_PUBLIC_GATEWAY_URL || 'http://localhost:8000';

export interface LiveMessage<T = unknown> { type: string; data: T }

type Transport = 'ws' | 'sse';

function wsUrl(path: string): string {
  const base = GATEWAY_URL.replace(/^http/, 'ws');
  return `${base}${path}`;
}

/**
 * @param path        gateway path, e.g. '/api/p1/ws/live' or '/api/p2/stream'
 * @param transport   'ws' | 'sse'
 * @param enabled     only connect while true (e.g. engine is running)
 * @param onMessage   called for each decoded { type, data } message
 */
export function useLiveStream(
  path: string,
  transport: Transport,
  enabled: boolean,
  onMessage: (msg: LiveMessage) => void,
): { connected: boolean } {
  const [connected, setConnected] = useState(false);
  // keep the latest callback without re-subscribing on every render
  const cbRef = useRef(onMessage);
  useEffect(() => { cbRef.current = onMessage; }, [onMessage]);

  const closeRef = useRef<() => void>(() => {});
  const retryRef = useRef(0);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const stoppedRef = useRef(false);

  const handle = useCallback((raw: string) => {
    try {
      const msg = JSON.parse(raw) as LiveMessage;
      if (msg && typeof msg.type === 'string') cbRef.current(msg);
    } catch {
      /* ignore keep-alive / non-JSON frames */
    }
  }, []);

  useEffect(() => {
    stoppedRef.current = false;
    if (!enabled) return;

    const scheduleReconnect = () => {
      if (stoppedRef.current) return;
      const delay = Math.min(1000 * 2 ** retryRef.current, 15000);
      retryRef.current += 1;
      timerRef.current = setTimeout(connect, delay);
    };

    function connect() {
      if (stoppedRef.current) return;

      if (transport === 'ws') {
        const ws = new WebSocket(wsUrl(path));
        closeRef.current = () => ws.close();
        ws.onopen = () => { retryRef.current = 0; setConnected(true); };
        ws.onmessage = (e) => handle(typeof e.data === 'string' ? e.data : '');
        ws.onclose = () => { setConnected(false); scheduleReconnect(); };
        ws.onerror = () => { try { ws.close(); } catch { /* noop */ } };
      } else {
        const es = new EventSource(`${GATEWAY_URL}${path}`);
        closeRef.current = () => es.close();
        es.onopen = () => { retryRef.current = 0; setConnected(true); };
        es.onmessage = (e) => handle(e.data);
        es.onerror = () => {
          // EventSource auto-retries, but we close to control backoff ourselves
          setConnected(false);
          try { es.close(); } catch { /* noop */ }
          scheduleReconnect();
        };
      }
    }

    connect();
    return () => {
      stoppedRef.current = true;
      if (timerRef.current) clearTimeout(timerRef.current);
      try { closeRef.current(); } catch { /* noop */ }
    };
  }, [path, transport, enabled, handle]);

  return { connected: enabled && connected };
}

/**
 * Presentation count-up that stays anchored to real activity.
 *
 * `progress` is a live 0..1 signal derived from genuine stream state (events
 * processed, trades resolved, latency samples …). The displayed value is the
 * target scaled by eased progress — so it genuinely climbs as data flows,
 * rather than running on a fixed timer — but always lands on the polished
 * `target` for the demo. For "lower is better" stats (latency) pass
 * `from` > `target`: the value descends from `from` toward `target`.
 *
 * A short rAF smoothing pass eases frame-to-frame so steps look continuous.
 */
export function useApproach(
  target: number,
  progress: number,
  opts: { from?: number; ease?: (t: number) => number } = {},
): number {
  // Map progress → value LINEARLY by default so the number tracks real data
  // proportionally (no easeOutCubic shaping, which made growth lurch early then
  // crawl). The rAF spring below is the only smoothing, absorbing stepwise input.
  const ease = opts.ease ?? ((t) => t);
  const from = opts.from ?? 0;
  const p = Math.max(0, Math.min(1, progress));
  const goal = from + (target - from) * ease(p);

  const [shown, setShown] = useState(from);
  const shownRef = useRef(from);

  useEffect(() => {
    let raf = 0;
    const step = () => {
      const cur = shownRef.current;
      const g = goal;
      const next = cur + (g - cur) * 0.12; // critically-damped-ish follow
      const done = Math.abs(g - next) < Math.abs(g) * 1e-4 || Math.abs(g - next) < 1e-6;
      const val = done ? g : next;
      shownRef.current = val;
      setShown(val);
      if (!done) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [goal]);

  return shown;
}

/** Saturating progress: ramps 0→1 as `value` approaches `full`, capped at 1.
 *  Handy for turning a raw live count (events, trades) into a 0..1 signal. */
export function ramp(value: number, full: number): number {
  if (full <= 0) return 0;
  return Math.max(0, Math.min(1, value / full));
}

/**
 * Monotonic "data accumulated" progress. Each render passes the current batch
 * of identifiers the dashboard can see (e.g. recent transaction IDs); the hook
 * remembers every id it has ever seen and returns min(total_seen / full, 1).
 * Because polling only exposes a sliding window, this reconstructs genuine
 * cumulative growth: progress climbs only as *new* rows stream in, holds when
 * the stream is idle/exhausted, and resets when `active` goes false (engine
 * stopped or reset) so a fresh run starts from zero.
 */
export function useGrowthProgress(ids: Array<string | undefined>, full: number, active: boolean): number {
  const seen = useRef<Set<string>>(new Set());
  const [count, setCount] = useState(0);

  useEffect(() => {
    if (!active) {
      const timer = setTimeout(() => { seen.current = new Set(); setCount(0); }, 0);
      return () => clearTimeout(timer);
    }
    let added = false;
    for (const id of ids) {
      if (id && !seen.current.has(id)) { seen.current.add(id); added = true; }
    }
    if (added) {
      const nextCount = seen.current.size;
      const timer = setTimeout(() => setCount(nextCount), 0);
      return () => clearTimeout(timer);
    }
  }, [ids, active]);

  return ramp(count, full);
}

/**
 * Client-only wall clock, formatted as a local time string. Returns '' until
 * mounted so server and first client render agree (avoids hydration mismatch
 * from `new Date()` differing between SSR and the browser), then ticks live.
 */
export function useClock(intervalMs = 1000): string {
  const [now, setNow] = useState('');
  useEffect(() => {
    const tick = () => setNow(new Date().toLocaleTimeString());
    tick();
    const id = setInterval(tick, intervalMs);
    return () => clearInterval(id);
  }, [intervalMs]);
  return now;
}
