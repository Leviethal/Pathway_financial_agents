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
  cbRef.current = onMessage;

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
    if (!enabled) { setConnected(false); return; }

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
      setConnected(false);
      if (timerRef.current) clearTimeout(timerRef.current);
      try { closeRef.current(); } catch { /* noop */ }
    };
  }, [path, transport, enabled, handle]);

  return { connected };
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
