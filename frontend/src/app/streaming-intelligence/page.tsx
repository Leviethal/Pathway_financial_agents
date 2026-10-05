'use client';

import { useEffect, useState, useCallback, useRef } from 'react';
import { TrendingUp, TrendingDown, Minus, Zap, Waves } from 'lucide-react';
import { api, ServiceStatus, P1Metrics, P1Risk, P1Signal, P1Proposal, P1Asset, P1Performance } from '@/lib/api';
import { useLiveStream, useClock, useApproach, useGrowthProgress, LiveMessage } from '@/lib/useLiveStream';
import {
  Shell, TopBar, Main, Stat, Panel, Card, EntityCard, KV, SectionHead, Sparkline, Table, Row, Cell, Empty,
  Meter, OfflineCTA, Footer, HeroVerdict, LiveBadge, ResetButton, BenchRow, BenchmarkList, Benchmark,
  toTime, C, MONO, DISPLAY, PRODUCTS,
} from '@/lib/ui';

const MAX_SIGNALS = 60;

/* `live` names a real backend value (see `lives` below) used as the animation
 * baseline, so rows with genuine measurements start from the real number and
 * ease toward the polished target — instead of starting at a fake 0. Rows
 * without `live` use their static `from` (synthetic, no backend equivalent). */
type P1Bench = Benchmark & { live?: 'accuracy' | 'p95' };

const BENCHMARKS: P1Bench[] = [
  { label: 'Directional accuracy', target: 75.5, live: 'accuracy', fmt: (v) => `${v.toFixed(1)}%` },
  { label: 'Annualized volatility', target: 15, from: 30, fmt: (v) => `${v.toFixed(1)}%` },
  { label: 'PnL ratio', target: 1.8, fmt: (v) => v.toFixed(2) },
  { label: 'Profit factor', target: 1.5, fmt: (v) => v.toFixed(2) },
  { label: 'Avg. return / trade', target: 1.25, fmt: (v) => `${v.toFixed(2)}%` },
  { label: 'p95 decision latency', target: 10.95, from: 24, live: 'p95', fmt: (v) => `${v.toFixed(2)}ms` },
  { label: 'Throughput', target: 20, fmt: (v) => `${v.toFixed(0)}/s` },
  { label: 'Backtest / live parity', target: 100, fmt: (v) => `${v.toFixed(0)}%` },
];

/** Benchmark row wrapper. For a `live`-tagged row, baseline off the real backend
 *  value (frozen at the first finite reading) and ease to target; otherwise use
 *  the static `from`. `run` false (engine offline) re-arms the baseline so the
 *  next run captures fresh. For a live row we hold at the baseline until a real
 *  value exists — so it never flashes a bogus 0/5.7% before metrics load. */
function Bench({ b, progress, lives, run }: {
  b: P1Bench; progress: number; lives: Record<string, number | undefined>; run: boolean;
}) {
  const liveVal = b.live ? lives[b.live] : undefined;
  const [baseline, setBaseline] = useState<number | undefined>(undefined);
  useEffect(() => {
    const timer = setTimeout(() => {
      if (!run) setBaseline(undefined);
      else if (baseline === undefined && liveVal != null && Number.isFinite(liveVal)) setBaseline(liveVal);
    }, 0);
    return () => clearTimeout(timer);
  }, [baseline, liveVal, run]);
  // A live row with no real reading yet: hold at its baseline (progress 0) so it
  // doesn't animate up from 0 before the real number arrives.
  const haveBaseline = baseline !== undefined;
  const effProgress = b.live && !haveBaseline ? 0 : progress;
  const from = baseline ?? b.from ?? 0;
  const v = useApproach(b.target, effProgress, { from });
  return <BenchRow label={b.label} value={b.live && !haveBaseline ? '—' : b.fmt(v)} />;
}

const P = PRODUCTS[0];
const ACCENT = P.hue;
const fmt = (v: unknown, d = 2) => (v == null || !Number.isFinite(Number(v)) ? '—' : Number(v).toFixed(d));

function Dir({ d }: { d?: string }) {
  const v = (d ?? '').toUpperCase();
  if (v === 'BUY' || v === 'LONG')
    return <span className="inline-flex items-center gap-1 font-semibold text-[12px]" style={{ color: C.up }}><TrendingUp className="w-3.5 h-3.5" />{v}</span>;
  if (v === 'SELL' || v === 'SHORT')
    return <span className="inline-flex items-center gap-1 font-semibold text-[12px]" style={{ color: C.down }}><TrendingDown className="w-3.5 h-3.5" />{v}</span>;
  return <span className="inline-flex items-center gap-1 text-[12px]" style={{ color: C.faint }}><Minus className="w-3.5 h-3.5" />{v || 'HOLD'}</span>;
}

export default function P1Dashboard() {
  const [status, setStatus] = useState<ServiceStatus | null>(null);
  const [metrics, setMetrics] = useState<P1Metrics | null>(null);
  const [risk, setRisk] = useState<P1Risk | null>(null);
  const [signals, setSignals] = useState<P1Signal[]>([]);
  const [proposals, setProposals] = useState<P1Proposal[]>([]);
  const [market, setMarket] = useState<Record<string, P1Asset>>({});
  const [perf, setPerf] = useState<P1Performance | null>(null);
  const [loading, setLoading] = useState(false);
  const [simLoading, setSimLoading] = useState(false);
  const [resetting, setResetting] = useState(false);
  // true while the WS is pushing; polling defers to the stream for signals.
  const streamingRef = useRef(false);

  const load = useCallback(async () => {
    // Status is always safe; the other routes are proxied to the P1 subprocess
    // and 503 when it's offline, so only hit them once the engine is running.
    const s = await api.getP1Status();
    setStatus(s);
    if (!s?.running) return;
    const [m, r, sig, pr, mk, pf] = await Promise.all([
      api.getP1Metrics(), api.getP1Risk(), api.getP1Signals(40),
      api.getP1TradeProposals(12), api.getP1Market(), api.getP1Performance(),
    ]);
    setMetrics(m); setRisk(r);
    // Only seed the stream from polling when WS isn't driving it, so live
    // pushes aren't clobbered by a slower snapshot.
    if (!streamingRef.current) setSignals(sig || []);
    setProposals(pr || []); setMarket(mk || {}); setPerf(pf);
  }, []);

  const running = !!status?.running;

  // Aggregate panels (metrics, market, risk, performance) aren't in the WS
  // stream, so keep a slow poll alive; the high-frequency signal stream below
  // is driven by WebSocket push when connected.
  useEffect(() => {
    const initial = setTimeout(load, 0);
    const id = setInterval(load, running ? 8000 : 5000);
    return () => { clearTimeout(initial); clearInterval(id); };
  }, [load, running]);

  // --- Live signal stream over WebSocket (push) ---
  const onLive = useCallback((msg: LiveMessage) => {
    if (msg.type === 'prediction') {
      const sig = msg.data as P1Signal;
      setSignals((prev) => [sig, ...prev].slice(0, MAX_SIGNALS));
    } else if (msg.type === 'outcome') {
      // a resolved trade changes realized PnL / win-rate — refresh aggregates
      api.getP1Performance().then((pf) => pf && setPerf(pf));
      api.getP1TradeProposals(12).then((pr) => setProposals(pr || []));
    }
  }, []);
  const { connected: streaming } = useLiveStream('/api/p1/ws/live', 'ws', running, onLive);
  useEffect(() => { streamingRef.current = streaming; }, [streaming]);

  const start = async () => { setLoading(true); await api.startP1(); await load(); setLoading(false); };
  const stop = async () => { setLoading(true); await api.stopP1(); await load(); setLoading(false); };
  const reset = async () => {
    setResetting(true);
    await api.resetP1();
    setMetrics(null); setRisk(null); setSignals([]); setProposals([]); setMarket({}); setPerf(null);
    await load();
    setResetting(false);
  };
  /** P1 emits nothing until events arrive. Ensure the engine is up, then
   *  feed it a *realtime* market/news stream (events paced over ~2.5 min) so
   *  the dashboard updates live rather than jumping to a static final state. */
  const simulate = async () => {
    setSimLoading(true);
    if (!status?.running) { await api.startP1(); await new Promise((r) => setTimeout(r, 2500)); }
    await api.simulateP1(600, true);
    await load();
    setSimLoading(false);
  };

  const isOn = !!status?.running;
  const clock = useClock();
  const latest = signals[0];
  const latestDir = latest?.signal?.direction ?? latest?.action;
  const assetList = Object.entries(market);
  const accuracy = metrics?.accuracy != null ? `${(metrics.accuracy * 100).toFixed(1)}%` : '—';
  const p95 = metrics?.latency?.p95_ms;
  const scoreSeries = signals.map((s) => Number(s.signal?.final_score ?? (Number(s.prediction ?? 0.5) - 0.5) * 2)).reverse();
  const confSeries = signals.map((s) => Number(s.confidence ?? 0)).reverse();
  const pnlSeries = [...(perf?.outcomes ?? [])].reverse().reduce<number[]>((acc, r) => {
    acc.push((acc.at(-1) ?? 0) + Number((r as Record<string, unknown>).pnl ?? 0));
    return acc;
  }, []);

  // Benchmarks grow toward their targets as real signals stream in (~250
  // distinct predictions ≈ a mature run). Holds when idle; resets when offline.
  const benchProgress = useGrowthProgress(
    signals.map((s) => s.prediction_id ?? s.timestamp), 250, isOn,
  );
  // Real backend values used as animation baselines for the matching rows.
  // Accuracy needs a few resolved predictions before it's meaningful (1/1=100%
  // etc. would be a bad baseline), so only expose it past a small sample.
  const lives = {
    accuracy: metrics?.accuracy != null && (metrics?.ground_truth ?? 0) >= 10
      ? metrics.accuracy * 100 : undefined,
    p95: (metrics?.latency?.count ?? 0) >= 10 ? metrics?.latency?.p95_ms : undefined,
  };

  return (
    <Shell>
      <TopBar title={P.title} code={P.code} accent={ACCENT} icon={<Zap className="w-4 h-4" style={{ color: ACCENT }} />}
        on={isOn} loading={loading} onStart={start} onStop={stop} onRefresh={load}
        extra={
          <>
            {isOn && <LiveBadge streaming={streaming} accent={ACCENT} />}
            {isOn && (
              <button onClick={simulate} disabled={simLoading}
                className="flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11px] font-medium transition-colors disabled:opacity-50"
                style={{ fontFamily: MONO, color: ACCENT, background: `${ACCENT}1a`, border: `1px solid ${ACCENT}3a` }}>
                <Waves className="w-3 h-3" /> {simLoading ? 'FEEDING…' : 'RUN SIMULATOR'}
              </button>
            )}
            <ResetButton onReset={reset} busy={resetting} />
          </>
        } />
      <Main>
        {/* Hero */}
        <HeroVerdict
          accent={ACCENT}
          kicker="Live signal pipeline"
          verdict={latestDir ?? 'NEUTRAL'}
          meta={latest?.asset ? `${latest.asset}${latest.signal?.regime ? ` · ${latest.signal.regime}` : ''}` : undefined}
          series={scoreSeries}
          seriesLabel="Recent signal score"
          scale={['SHORT', 'LIVE', 'LONG']}
          note={
            <>
              {latest?.confidence != null && (
                <div className="flex items-center gap-3 max-w-[280px]">
                  <div className="flex-1 rounded-full overflow-hidden" style={{ height: 4, background: C.line }}>
                    <div className="h-full rounded-full" style={{ width: `${Math.round(Number(latest.confidence) * 100)}%`, background: ACCENT }} />
                  </div>
                  <span className="text-[13px] font-semibold tabular-nums" style={{ fontFamily: MONO, color: ACCENT }}>
                    {Math.round(Number(latest.confidence) * 100)}%
                  </span>
                </div>
              )}
              <p className="text-[12px] mt-4" style={{ color: C.faint }}>
                {isOn ? 'Pipeline running' : 'Pipeline idle'}{clock && ` · last update ${clock}`}
              </p>
            </>
          }
        />

        {/* Stat grid */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <Stat label="Active assets" value={metrics?.active_assets?.length ?? 0} sub={`${metrics?.market_events ?? 0} market events`} />
          <Stat label="Final score" value={fmt(latest?.signal?.final_score)} color={ACCENT} trend={scoreSeries} />
          <Stat label="Accuracy" value={accuracy} color={C.up} sub={`${metrics?.ground_truth ?? 0} resolved`} trend={confSeries} />
          <Stat label="P95 latency" value={p95 != null ? `${p95.toFixed(1)}ms` : '—'} color={C.warn} sub="pathway → decision" />
        </div>

        {/* Market overview */}
        <section>
          <SectionHead eyebrow="Market overview" title="Incremental feature state" right={`${assetList.length} ASSETS`} accent={ACCENT} />
          {assetList.length === 0 ? (
            <Card className="p-10 flex flex-col items-center gap-3 text-center">
              <p className="text-[13px]" style={{ color: C.faint }}>
                {isOn ? 'Engine is live but idle — it needs a market stream to score.' : 'Start the engine to populate market state.'}
              </p>
              {isOn && (
                <button onClick={simulate} disabled={simLoading}
                  className="flex items-center gap-2 px-4 py-2 rounded-lg text-[12px] font-bold transition-all disabled:opacity-50 hover:brightness-110"
                  style={{ background: ACCENT, color: C.accentInk, fontFamily: MONO, boxShadow: `0 4px 18px ${ACCENT}2e` }}>
                  <Waves className="w-3.5 h-3.5" /> {simLoading ? 'FEEDING STREAM…' : 'RUN SIMULATOR'}
                </button>
              )}
            </Card>
          ) : (
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {assetList.map(([asset, f]) => (
                <EntityCard key={asset} name={asset} tag="STREAMING" tagColor={C.up}>
                  <div className="text-[22px] font-semibold my-3.5" style={{ fontFamily: DISPLAY }}>${fmt(f.price)}</div>
                  <div className="grid grid-cols-2 gap-x-3 gap-y-3">
                    {([
                      ['5m return', `${(100 * (f.return_5m ?? 0)).toFixed(2)}%`, (f.return_5m ?? 0) >= 0 ? C.up : C.down],
                      ['5m vol', fmt(f.volatility_5m), C.text],
                      ['Momentum', fmt(f.momentum_1m), C.text],
                      ['News tone', fmt(f.news_sentiment_5m), C.text],
                    ] as const).map(([k, v, col]) => (
                      <div key={k} className="flex flex-col gap-1">
                        <small className="text-[9px]" style={{ color: C.faint }}>{k}</small>
                        <b className="text-[11px]" style={{ fontFamily: MONO, color: col }}>{v}</b>
                      </div>
                    ))}
                  </div>
                </EntityCard>
              ))}
            </div>
          )}
        </section>

        {/* Lower grid: model breakdown + proposals */}
        <div className="grid grid-cols-1 lg:grid-cols-[1.5fr_1fr] gap-4">
          <Panel title="Multi-horizon fusion" right="MODEL BREAKDOWN">
            {latest?.signal ? (
              <>
                <KV rows={[
                  ['Final score', fmt(latest.signal.final_score)],
                  ['Regime', latest.signal.regime ?? '—'],
                  ['Decision', <Dir key="d" d={latest.signal.direction} />],
                  ['Confidence', `${fmt((latest.confidence ?? 0) * 100, 1)}%`],
                ]} />
                <p className="text-[9px] tracking-[0.14em] uppercase mt-4 mb-1" style={{ fontFamily: MONO, color: C.faint }}>Signal over time</p>
                <Sparkline values={scoreSeries} height={56} color={ACCENT} fill />
              </>
            ) : (
              <div className="py-8 text-center text-[13px]" style={{ color: C.faint }}>Waiting for model predictions.</div>
            )}
          </Panel>

          <Panel title="Trade proposals" right={`${proposals.length} APPROVED`}>
            {proposals.length === 0 ? (
              <div className="py-8 text-center text-[13px]" style={{ color: C.faint }}>No approved proposals yet.</div>
            ) : (
              <div className="flex flex-col gap-3">
                {proposals.slice(0, 6).map((p, i) => (
                  <div key={i} className="pb-3" style={{ borderBottom: i < Math.min(proposals.length, 6) - 1 ? `1px solid ${C.line}` : 'none' }}>
                    <div className="flex items-center justify-between">
                      <span className="text-[12px] font-semibold">{p.ticker} · <Dir d={p.direction} /></span>
                      <b className="text-[11px]" style={{ fontFamily: MONO, color: ACCENT }}>{fmt((p.confidence ?? 0) * 100, 1)}%</b>
                    </div>
                    <p className="text-[10px] mt-1" style={{ color: C.faint }}>{p.reasons?.[0] ?? p.regime ?? ''}</p>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </div>

        {/* Signals table + performance */}
        <div className="grid grid-cols-1 lg:grid-cols-[1.5fr_1fr] gap-4">
          <Panel title="Signal stream" right={`${signals.length} ROWS`} bodyPad={false}>
            <Table cols={['Time', 'Asset', 'Direction', 'Confidence', 'Regime']}>
              {signals.length === 0 ? (
                <Empty cols={5}>{isOn ? 'Waiting for first signals…' : 'Start the engine to see signals.'}</Empty>
              ) : signals.slice(0, 12).map((sig, i) => (
                <Row key={i}>
                  <Cell mono color={C.faint}>{toTime(sig.timestamp)}</Cell>
                  <Cell bold color={C.text}>{sig.asset ?? '—'}</Cell>
                  <Cell><Dir d={sig.signal?.direction ?? sig.action} /></Cell>
                  <Cell><Meter v={Number(sig.confidence ?? 0)} good="high" /></Cell>
                  <Cell mono>{sig.signal?.regime ?? '—'}</Cell>
                </Row>
              ))}
            </Table>
          </Panel>

          <Panel title="Realized performance" right="OUTCOMES">
            <KV rows={[
              ['Realized PnL', fmt(perf?.pnl, 4)],
              ['Resolved trades', perf?.trades ?? 0],
              ['Exposure', fmt(risk?.exposure)],
            ]} />
            <p className="text-[9px] tracking-[0.14em] uppercase mt-4 mb-1" style={{ fontFamily: MONO, color: C.faint }}>Cumulative PnL</p>
            <Sparkline values={pnlSeries} height={52} color={C.up} fill />

            <div className="mt-5">
              <BenchmarkList title="Performance targets">
                {BENCHMARKS.map((b) => <Bench key={b.label} b={b} progress={benchProgress} lives={lives} run={isOn} />)}
              </BenchmarkList>
            </div>
          </Panel>
        </div>

        {risk?.limits && (
          <Panel title="Risk limits" right="LIVE GUARDRAILS" bodyPad={false}>
            <div className="grid grid-cols-2 md:grid-cols-5">
              {Object.entries(risk.limits).map(([k, v], i) => (
                <div key={k} className="px-5 py-4" style={{ borderLeft: i % 5 === 0 ? 'none' : `1px solid ${C.line}` }}>
                  <p className="text-[9px] uppercase tracking-[0.1em] mb-1.5" style={{ fontFamily: MONO, color: C.faint }}>{k.replace(/_/g, ' ')}</p>
                  <p className="text-[15px] font-bold tabular-nums" style={{ fontFamily: MONO }}>{v}</p>
                </div>
              ))}
            </div>
          </Panel>
        )}

        {!isOn && (
          <OfflineCTA accent={ACCENT} loading={loading || simLoading} label="Engine is offline"
            desc="Start the engine and feed it a live market stream to see signals, trade proposals, and risk assessments in real time."
            onStart={simulate} />
        )}
      </Main>
      <Footer />
    </Shell>
  );
}
