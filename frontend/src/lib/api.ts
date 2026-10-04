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

export interface P1Metrics {
  assets_count?: number;
  predictions_total?: number;
  alerts_count?: number;
  model_version?: string;
}

export interface P1Signal {
  timestamp?: string;
  asset?: string;
  direction?: string;
  confidence?: number;
  source?: string;
}

export interface P2Metrics {
  decisions_this_run?: number;
  latency?: { mean_ms?: number; p95_ms?: number };
  labeled_examples?: number;
  lightgbm_ready?: boolean;
}

export interface P2Decision {
  transaction_id?: string;
  sender_id?: string;
  receiver_id?: string;
  amount?: number;
  composite_risk?: number;
  action?: string;
}

export interface P3DecisionRecord {
  transaction_id?: string;
  sender_id?: string;
  receiver_id?: string;
  amount?: string;
  decision?: string;
  action?: string;
}

export interface P3ScreenedRecord {
  transaction_id?: string;
  account_id?: string;
  sanctioned?: string;
  blacklisted?: string;
}

export const api = {
  getP1Status: () => fetchJson<ServiceStatus>('/api/p1/status'),
  startP1: () => fetchJson<Record<string, unknown>>('/api/p1/start', { method: 'POST' }),
  stopP1: () => fetchJson<Record<string, unknown>>('/api/p1/stop', { method: 'POST' }),
  getP1Metrics: () => fetchJson<P1Metrics>('/api/p1/metrics'),
  getP1Signals: (limit = 50) => fetchJson<P1Signal[]>(`/api/p1/signals?limit=${limit}`),
  getP1Latency: () => fetchJson<Record<string, unknown>>('/api/p1/latency'),
  getP1Risk: () => fetchJson<Record<string, unknown>>('/api/p1/risk'),
  getP1Logs: (lines = 50) => fetchJson<string[]>(`/api/p1/logs?lines=${lines}`),
  getP1Market: () => fetchJson<Record<string, unknown>>('/api/p1/market'),
  getP1TradeProposals: (limit = 100) => fetchJson<Record<string, unknown>[]>(`/api/p1/trade-proposals?limit=${limit}`),
  getP1News: (limit = 100) => fetchJson<Record<string, unknown>[]>(`/api/p1/news?limit=${limit}`),
  getP1Performance: () => fetchJson<Record<string, unknown>>('/api/p1/performance'),
  getP1History: (asset?: string, limit = 300) => fetchJson<Record<string, unknown>>(`/api/p1/history?limit=${limit}${asset ? `&asset=${asset}` : ''}`),
  getP1Config: () => fetchJson<Record<string, unknown>>('/api/p1/config'),

  getP2Status: () => fetchJson<ServiceStatus>('/api/p2/status'),
  startP2: (mode = 'stream') => fetchJson<Record<string, unknown>>('/api/p2/start', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode }) }),
  stopP2: () => fetchJson<Record<string, unknown>>('/api/p2/stop', { method: 'POST' }),
  getP2Metrics: () => fetchJson<P2Metrics>('/api/p2/metrics'),
  getP2Decisions: (limit = 50) => fetchJson<P2Decision[]>(`/api/p2/decisions?limit=${limit}`),
  getP2PathwayDecisions: (limit = 50) => fetchJson<P2Decision[]>(`/api/p2/pathway-decisions?limit=${limit}`),
  getP2Cases: (limit = 20) => fetchJson<Record<string, unknown>[]>(`/api/p2/case-queue?limit=${limit}`),
  getP2SarDrafts: (limit = 20) => fetchJson<Record<string, unknown>[]>(`/api/p2/sar-drafts?limit=${limit}`),
  getP2AnalystNotifications: (limit = 20) => fetchJson<Record<string, unknown>[]>(`/api/p2/analyst-notifications?limit=${limit}`),
  getP2Logs: (lines = 50) => fetchJson<string[]>(`/api/p2/logs?lines=${lines}`),

  getP3Status: () => fetchJson<ServiceStatus>('/api/p3/status'),
  startP3: () => fetchJson<Record<string, unknown>>('/api/p3/start', { method: 'POST' }),
  stopP3: () => fetchJson<Record<string, unknown>>('/api/p3/stop', { method: 'POST' }),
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
};
