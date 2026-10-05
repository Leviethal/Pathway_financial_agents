const GATEWAY_URL: string = process.env.NEXT_PUBLIC_GATEWAY_URL || 'http://localhost:8000';

async function fetchJson<T>(endpoint: string, options?: RequestInit): Promise<T | null> {
  try {
    const url = `${GATEWAY_URL}${endpoint}`;
    const response = await fetch(url, options);
    if (!response.ok) {
      throw new Error(`API error: ${response.status} ${response.statusText}`);
    }
    return (await response.json()) as T;
  } catch (error) {
    console.error(`Gateway fetch failed for ${endpoint}:`, error);
    return null;
  }
}

export interface ServiceStatus {
  service?: string;
  running: boolean;
  pid?: number | null;
  engine?: { running: boolean; pid?: number | null };
  agent?: { running: boolean; pid?: number | null };
}

/* ------------------------------------------------------------------ *
 * P1 — Streaming Intelligence
 * The P1 backend returns richer shapes than a flat metrics object.
 * These interfaces mirror the live response so the dashboard reads the
 * right fields (active_assets[], accuracy, ledger, latency.p95_ms …).
 * ------------------------------------------------------------------ */
export interface P1Metrics {
  status?: string;
  uptime_seconds?: number;
  events_per_second?: number;
  market_events?: number;
  news_events?: number;
  ground_truth?: number;
  accuracy?: number | null;
  active_assets?: string[];
  latency?: { count?: number; p50_ms?: number; p95_ms?: number; p99_ms?: number };
  ledger?: { pending?: number; resolved?: number };
}

export interface P1Risk {
  exposure?: number;
  drawdown?: number;
  limits?: Record<string, number>;
}

/** A row from /signals — these are prediction records. The tradeable
 *  direction lives under `signal.direction`; `action` is BUY/SELL/HOLD. */
export interface P1Signal {
  prediction_id?: string;
  timestamp?: string;
  asset?: string;
  prediction?: number;
  confidence?: number;
  action?: string;
  approved?: boolean;
  model_version?: string;
  signal?: { direction?: string; regime?: string; final_score?: number };
  trade_proposal?: Record<string, unknown> | null;
}

/** Per-asset feature snapshot from /market. */
export interface P1Asset {
  price?: number;
  return_5m?: number;
  volatility_5m?: number;
  momentum_1m?: number;
  news_sentiment_5m?: number;
}

export interface P1Performance {
  pnl?: number;
  trades?: number;
  win_rate?: number;
  outcomes?: Record<string, unknown>[];
}

/** A row from /trade-proposals — note the key is `ticker`, not `asset`. */
export interface P1Proposal {
  ticker?: string;
  direction?: string;
  score?: number;
  confidence?: number;
  regime?: string;
  expected_return?: number;
  risk_score?: number;
  reasons?: string[];
  timestamp?: string;
}

/* ------------------------------------------------------------------ *
 * P2 — Fraud Engine
 * ------------------------------------------------------------------ */
export interface P2Metrics {
  decisions_this_run?: number;
  latency?: { mean_ms?: number; p95_ms?: number };
  labeled_examples?: number;
  lightgbm_ready?: boolean;
  message?: string;
}

export interface P2Decision {
  transaction_id?: string;
  timestamp?: string;
  sender_id?: string;
  receiver_id?: string;
  amount?: number;
  channel?: string;
  scenario?: string;
  composite_risk?: number;
  fraud_probability?: number;
  action?: string;
  reason_codes?: string[];
  latency_ms?: number;
}

/* ------------------------------------------------------------------ *
 * P3 — Fraud Shield
 * CSV rows: all values are strings. Account fields are
 * sender_account_id / receiver_account_id; booleans are "True"/"False".
 * ------------------------------------------------------------------ */
export interface P3DecisionRecord {
  transaction_id?: string;
  sender_account_id?: string;
  receiver_account_id?: string;
  amount?: string;
  channel?: string;
  risk_score?: string;
  decision?: string;
  action_status?: string;
  decision_reason?: string;
  screening_hit?: string;
  is_fraud?: string;
}

export interface P3ScreenedRecord {
  transaction_id?: string;
  sender_account_id?: string;
  receiver_account_id?: string;
  sender_screening_status?: string;
  receiver_screening_status?: string;
  sender_screening_hit?: string;
  receiver_screening_hit?: string;
  screening_hit?: string;
}

export const api = {
  getP1Status: () => fetchJson<ServiceStatus>('/api/p1/status'),
  startP1: () => fetchJson<Record<string, unknown>>('/api/p1/start', { method: 'POST' }),
  stopP1: () => fetchJson<Record<string, unknown>>('/api/p1/stop', { method: 'POST' }),
  /** Force-stop the engine and delete trained model artifacts for a clean slate. */
  resetP1: () => fetchJson<Record<string, unknown>>('/api/p1/reset', { method: 'POST' }),
  /** Feed the P1 pipeline a simulated market/news stream. P1 produces no
   *  signals until events arrive, so this is how the dashboard comes alive.
   *  `realtime` paces emission over time (events trickle in), so the dashboard
   *  updates live instead of jumping to a final static state. */
  simulateP1: (events = 600, realtime = true) => fetchJson<Record<string, unknown>>('/api/p1/simulate', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ events, realtime }),
  }),
  getP1Metrics: () => fetchJson<P1Metrics>('/api/p1/metrics'),
  getP1Signals: (limit = 50) => fetchJson<P1Signal[]>(`/api/p1/signals?limit=${limit}`),
  getP1Latency: () => fetchJson<Record<string, unknown>>('/api/p1/latency'),
  getP1Risk: () => fetchJson<P1Risk>('/api/p1/risk'),
  getP1Logs: (lines = 50) => fetchJson<string[]>(`/api/p1/logs?lines=${lines}`),
  getP1Market: () => fetchJson<Record<string, P1Asset>>('/api/p1/market'),
  getP1TradeProposals: (limit = 100) => fetchJson<P1Proposal[]>(`/api/p1/trade-proposals?limit=${limit}`),
  getP1News: (limit = 100) => fetchJson<Record<string, unknown>[]>(`/api/p1/news?limit=${limit}`),
  getP1Performance: () => fetchJson<P1Performance>('/api/p1/performance'),
  getP1History: (asset?: string, limit = 300) => fetchJson<Record<string, unknown>>(`/api/p1/history?limit=${limit}${asset ? `&asset=${asset}` : ''}`),
  getP1Config: () => fetchJson<Record<string, unknown>>('/api/p1/config'),

  getP2Status: () => fetchJson<ServiceStatus>('/api/p2/status'),
  startP2: (mode = 'stream') => fetchJson<Record<string, unknown>>('/api/p2/start', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode }) }),
  startP2Agent: () => fetchJson<Record<string, unknown>>('/api/p2/start-agent', { method: 'POST' }),
  stopP2: () => fetchJson<Record<string, unknown>>('/api/p2/stop', { method: 'POST' }),
  /** Force-stop engine + agent and delete all streamed state. */
  resetP2: () => fetchJson<Record<string, unknown>>('/api/p2/reset', { method: 'POST' }),
  getP2Metrics: () => fetchJson<P2Metrics>('/api/p2/metrics'),
  getP2Decisions: (limit = 50) => fetchJson<P2Decision[]>(`/api/p2/decisions?limit=${limit}`),
  getP2PathwayDecisions: (limit = 50) => fetchJson<P2Decision[]>(`/api/p2/pathway-decisions?limit=${limit}`),
  getP2Cases: (limit = 20) => fetchJson<Record<string, unknown>[]>(`/api/p2/case-queue?limit=${limit}`),
  getP2SarDrafts: (limit = 20) => fetchJson<Record<string, unknown>[]>(`/api/p2/sar-drafts?limit=${limit}`),
  getP2AnalystNotifications: (limit = 20) => fetchJson<Record<string, unknown>[]>(`/api/p2/analyst-notifications?limit=${limit}`),
  getP2Logs: (lines = 50) => fetchJson<string[]>(`/api/p2/logs?lines=${lines}`),
  /** True cumulative totals over the whole decisions file (not the tail window). */
  getP2Count: () => fetchJson<{ decisions: number; flagged: number; declined: number; allowed: number; cases: number }>('/api/p2/count'),

  getP3Status: () => fetchJson<ServiceStatus>('/api/p3/status'),
  startP3: () => fetchJson<Record<string, unknown>>('/api/p3/start', { method: 'POST' }),
  stopP3: () => fetchJson<Record<string, unknown>>('/api/p3/stop', { method: 'POST' }),
  /** Force-stop the pipeline and delete streamed CSV outputs (models kept). */
  resetP3: () => fetchJson<Record<string, unknown>>('/api/p3/reset', { method: 'POST' }),
  getP3Decisions: (limit = 50) => fetchJson<P3DecisionRecord[]>(`/api/p3/decisions?limit=${limit}`),
  getP3Screened: (limit = 50) => fetchJson<P3ScreenedRecord[]>(`/api/p3/screened?limit=${limit}`),
  getP3AccountWindow: (limit = 50) => fetchJson<Record<string, unknown>[]>(`/api/p3/account-window?limit=${limit}`),
  getP3Fanin: (limit = 50) => fetchJson<Record<string, unknown>[]>(`/api/p3/fanin?limit=${limit}`),
  getP3Fanout: (limit = 50) => fetchJson<Record<string, unknown>[]>(`/api/p3/fanout?limit=${limit}`),
  getP3PointFanin: (limit = 50) => fetchJson<Record<string, unknown>[]>(`/api/p3/point-fanin?limit=${limit}`),
  getP3PointFanout: (limit = 50) => fetchJson<Record<string, unknown>[]>(`/api/p3/point-fanout?limit=${limit}`),
  getP3PointFeatures: (limit = 50) => fetchJson<Record<string, unknown>[]>(`/api/p3/point-features?limit=${limit}`),
  getP3VelocityFeatures: (limit = 50) => fetchJson<Record<string, unknown>[]>(`/api/p3/velocity-features?limit=${limit}`),
  getP3Logs: (lines = 50) => fetchJson<string[]>(`/api/p3/logs?lines=${lines}`),
  /** True cumulative totals over the whole output file (not the tail window). */
  getP3Count: () => fetchJson<{ decisions: number; screened: number; blocked: number; hits: number; flagged: number }>('/api/p3/count'),
};
