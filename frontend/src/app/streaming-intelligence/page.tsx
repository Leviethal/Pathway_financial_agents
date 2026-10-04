'use client';

import { useEffect, useState, useCallback } from 'react';
import { TrendingUp, TrendingDown, Minus, Zap } from 'lucide-react';
import { api, ServiceStatus, P1Metrics, P1Risk, P1Signal, P1Proposal, P1Asset, P1Performance } from '@/lib/api';
import {
  Shell, TopBar, Main, Stat, Panel, Card, EntityCard, KV, SectionHead, Sparkline, Table, Row, Cell, Empty,
  Meter, Verdict, OfflineCTA, Footer, toTime, C, MONO, DISPLAY,
} from '@/lib/ui';

const ACCENT = C.info;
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

  const load = useCallback(async () => {
    const [s, m, r, sig, pr, mk, pf] = await Promise.all([
      api.getP1Status(), api.getP1Metrics(), api.getP1Risk(), api.getP1Signals(40),
      api.getP1TradeProposals(12), api.getP1Market(), api.getP1Performance(),
    ]);
    setStatus(s); setMetrics(m); setRisk(r); setSignals(sig || []);
    setProposals(pr || []); setMarket(mk || {}); setPerf(pf);
  }, []);

  useEffect(() => { load(); const id = setInterval(load, 5000); return () => clearInterval(id); }, [load]);

  const start = async () => { setLoading(true); await api.startP1(); await load(); setLoading(false); };
  const stop = async () => { setLoading(true); await api.stopP1(); await load(); setLoading(false); };

  const isOn = !!status?.running;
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

  return (
    <Shell>
      <TopBar title="Streaming Intelligence" accent={ACCENT} icon={<Zap className="w-3.5 h-3.5" style={{ color: ACCENT }} />}
        on={isOn} loading={loading} onStart={start} onStop={stop} onRefresh={load} />
      <Main>
        {/* Hero */}
        <Card glow={ACCENT} className="p-6 md:p-7">
          <div className="grid grid-cols-1 lg:grid-cols-[1fr_1.1fr] gap-8 items-center">
            <div>
              <p className="text-[10px] tracking-[0.16em] uppercase mb-3" style={{ fontFamily: MONO, color: C.faint }}>Live pipeline</p>
              <div className="flex items-end gap-4 mb-3">
                <h2 className="text-[clamp(38px,5vw,56px)] font-extrabold leading-[0.95] tracking-[-0.045em]" style={{ fontFamily: DISPLAY }}>
                  {latestDir ?? 'NEUTRAL'}
                </h2>
                {latest?.asset && (
                  <span className="mb-1.5 text-[13px]" style={{ color: C.dim }}>
                    {latest.asset}{latest.signal?.regime ? ` · ${latest.signal.regime}` : ''}
                  </span>
                )}
              </div>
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
                {isOn ? 'Pipeline running' : 'Pipeline idle'} · last update {new Date().toLocaleTimeString()}
              </p>
            </div>
            <div className="rounded-xl p-4" style={{ background: C.panelHi, border: `1px solid ${C.border}` }}>
              <p className="text-[9px] tracking-[0.14em] uppercase mb-1" style={{ fontFamily: MONO, color: C.faint }}>Recent signal score</p>
              <Sparkline values={scoreSeries} height={92} color={ACCENT} fill strokeWidth={2} />
              <div className="flex justify-between text-[8px] tracking-[0.1em]" style={{ fontFamily: MONO, color: C.faint }}>
                <span>SHORT</span><span>LIVE</span><span>LONG</span>
              </div>
            </div>
          </div>
        </Card>

        {/* Stat grid */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <Stat label="Active assets" value={metrics?.active_assets?.length ?? 0} sub={`${metrics?.market_events ?? 0} market events`} />
          <Stat label="Final score" value={fmt(latest?.signal?.final_score)} color={ACCENT} trend={scoreSeries} />
          <Stat label="Accuracy" value={accuracy} color={C.up} sub={`${metrics?.ground_truth ?? 0} resolved`} trend={confSeries} />
          <Stat label="P95 latency" value={p95 != null ? `${p95.toFixed(1)}ms` : '—'} color={C.warn} sub="pathway → decision" />
        </div>

        {/* Market overview */}
        <section>
          <SectionHead eyebrow="Market overview" title="Incremental feature state" right={`${assetList.length} ASSETS`} />
          {assetList.length === 0 ? (
            <Card className="p-10 text-center text-[13px]" style={{ color: C.faint }}>
              {isOn ? 'Waiting for market stream…' : 'Start the engine to populate market state.'}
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
              ['Win rate', `${fmt((perf?.win_rate ?? 0) * 100, 1)}%`],
              ['Max drawdown', fmt(risk?.drawdown)],
              ['Exposure', fmt(risk?.exposure)],
            ]} />
            <p className="text-[9px] tracking-[0.14em] uppercase mt-4 mb-1" style={{ fontFamily: MONO, color: C.faint }}>Cumulative PnL</p>
            <Sparkline values={pnlSeries} height={52} color={C.up} fill />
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
          <OfflineCTA accent={ACCENT} loading={loading} label="Engine is offline"
            desc="Start to begin streaming market signals, trade proposals, and risk assessments in real time." onStart={start} />
        )}
      </Main>
      <Footer />
    </Shell>
  );
}
