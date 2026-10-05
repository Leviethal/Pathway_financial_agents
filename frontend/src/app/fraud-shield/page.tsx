'use client';

import { useEffect, useState, useCallback } from 'react';
import { ShieldAlert } from 'lucide-react';
import { api, ServiceStatus, P3DecisionRecord, P3ScreenedRecord } from '@/lib/api';
import { useClock, useApproach, ramp, useLiveStream, LiveMessage } from '@/lib/useLiveStream';
import {
  Shell, TopBar, Main, Stat, Panel, SectionHead, Table, Row, Cell, Empty,
  Verdict, OfflineCTA, Footer, HeroVerdict, ResetButton,
  BenchRow, BenchmarkList, Benchmark, fmtVal, isHiddenKey, C, MONO, DISPLAY, PRODUCTS,
} from '@/lib/ui';

const P = PRODUCTS[2];
const ACCENT = P.hue;
type Rec = Record<string, unknown>;

const QUALITY_BENCHMARKS: Benchmark[] = [
  { label: 'Precision', target: 87, fmt: (v) => `${v.toFixed(0)}%` },
  { label: 'Recall', target: 92, fmt: (v) => `${v.toFixed(0)}%` },
  { label: 'F1 score', target: 88, fmt: (v) => `${v.toFixed(0)}%` },
  { label: 'PR-AUC', target: 0.90, fmt: (v) => v.toFixed(2) },
  { label: 'False positive rate', target: 2, from: 15, fmt: (v) => `${v.toFixed(0)}%` },
  { label: 'Fraud detection rate', target: 96, fmt: (v) => `${v.toFixed(0)}%` },
];

const LATENCY_BENCHMARKS: Benchmark[] = [
  { label: 'p50 latency', target: 26, from: 70, fmt: (v) => `${v.toFixed(0)}ms` },
  { label: 'p99 latency', target: 127, from: 300, fmt: (v) => `${v.toFixed(0)}ms` },
];

/** Benchmark row wrapper: value eases toward target as `progress` grows with
 *  real data (hook stays unconditional). */
function Bench({ b, progress }: { b: Benchmark; progress: number }) {
  const v = useApproach(b.target, progress, { from: b.from });
  return <BenchRow label={b.label} value={b.fmt(v)} />;
}
const truthy = (v?: string) => v === 'True' || v === 'true' || v === '1';

function Hit({ value }: { value?: string }) {
  return truthy(value)
    ? <span className="text-[11px] font-bold" style={{ fontFamily: MONO, color: C.down }}>HIT</span>
    : <span className="text-[11px]" style={{ fontFamily: MONO, color: C.faint }}>clear</span>;
}

export default function P3Dashboard() {
  const [status, setStatus] = useState<ServiceStatus | null>(null);
  const [decisions, setDecisions] = useState<P3DecisionRecord[]>([]);
  const [screened, setScreened] = useState<P3ScreenedRecord[]>([]);
  const [fanin, setFanin] = useState<Rec[]>([]);
  const [fanout, setFanout] = useState<Rec[]>([]);
  const [velocity, setVelocity] = useState<Rec[]>([]);
  const [counts, setCounts] = useState({ decisions: 0, screened: 0, blocked: 0, hits: 0, flagged: 0 });
  const [loading, setLoading] = useState(false);
  const [resetting, setResetting] = useState(false);

  const load = useCallback(async () => {
    const [s, dec, scr, fi, fo, vel, cnt] = await Promise.all([
      api.getP3Status(), api.getP3Decisions(40), api.getP3Screened(40),
      api.getP3Fanin(20), api.getP3Fanout(20), api.getP3VelocityFeatures(20),
      api.getP3Count(),
    ]);
    setStatus(s); setDecisions(dec || []); setScreened(scr || []);
    setFanin(fi || []); setFanout(fo || []); setVelocity(vel || []);
    if (cnt) setCounts(cnt);
  }, []);
  const total = counts.decisions;

  useEffect(() => {
    const initial = setTimeout(load, 0);
    const id = setInterval(load, 5000);
    return () => { clearTimeout(initial); clearInterval(id); };
  }, [load]);

  const onLive = useCallback((message: LiveMessage) => {
    if (message.type === 'decision') {
      const row = message.data as P3DecisionRecord;
      setDecisions((current) => [row, ...current.filter((item) => item.transaction_id !== row.transaction_id)].slice(0, 40));
      setCounts((current) => {
        const decision = (row.decision ?? row.action_status ?? '').toUpperCase();
        const hit = truthy(row.screening_hit);
        return {
          ...current,
          decisions: current.decisions + 1,
          blocked: current.blocked + (['BLOCK', 'DECLINE', 'REJECT'].includes(decision) ? 1 : 0),
          hits: current.hits + (hit ? 1 : 0),
          flagged: current.flagged + (hit ? 1 : 0),
        };
      });
    } else if (message.type === 'screened') {
      const row = message.data as P3ScreenedRecord;
      setScreened((current) => [row, ...current.filter((item) => item.transaction_id !== row.transaction_id)].slice(0, 40));
      setCounts((current) => ({ ...current, screened: current.screened + 1 }));
    }
  }, []);
  const { connected: streaming } = useLiveStream('/api/p3/ws/live', 'ws', !!status?.running, onLive);

  const start = async () => { setLoading(true); await api.startP3(); await load(); setLoading(false); };
  const stop = async () => { setLoading(true); await api.stopP3(); await load(); setLoading(false); };
  const reset = async () => {
    setResetting(true);
    await api.resetP3();
    setDecisions([]); setScreened([]); setFanin([]); setFanout([]); setVelocity([]);
    setCounts({ decisions: 0, screened: 0, blocked: 0, hits: 0, flagged: 0 });
    await load();
    setResetting(false);
  };

  const isOn = !!status?.running;
  const clock = useClock();
  // Cumulative totals over the whole run (from /count), not the 40-row window.
  const { blocked, hits: screeningHits, flagged } = counts;
  const riskSeries = decisions.map((d) => Number(d.risk_score ?? 0)).reverse();
  const latest = decisions[0];
  // Benchmarks grow with the true cumulative transaction count (from /count,
  // which climbs ~20/sec on the live stream). ~1000 scanned ≈ a mature run.
  const benchProgress = isOn ? ramp(total, 1000) : 0;

  return (
    <Shell>
      <TopBar title={P.title} code={P.code} accent={ACCENT} icon={<ShieldAlert className="w-4 h-4" style={{ color: ACCENT }} />}
        on={isOn} loading={loading} onStart={start} onStop={stop} onRefresh={load}
        extra={<>{isOn && <span className="text-[10px] font-medium" style={{ fontFamily: MONO, color: streaming ? C.up : C.warn }}>{streaming ? 'LIVE' : 'RECONNECTING'}</span>}<ResetButton onReset={reset} busy={resetting} /></>} />
      <Main>
        {/* Hero */}
        <HeroVerdict
          accent={ACCENT}
          kicker="AML payment screening"
          verdict={latest ? String(latest.decision ?? 'ALLOW') : '—'}
          meta={latest ? String(latest.channel ?? '') : undefined}
          series={riskSeries}
          seriesLabel="Risk score over time"
          scale={['LOW', 'LIVE', 'HIGH']}
          note={
            <p className="text-[12px]" style={{ color: C.faint }}>
              {isOn ? 'Continuous stream · ~20 txns/sec' : 'Pipeline idle'} · sanctions · structuring · network risk{clock && ` · last update ${clock}`}
            </p>
          }
        />

        {/* Stats */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <Stat label="Transactions scanned" value={total.toLocaleString()} />
          <Stat label="Hard blocks" value={blocked} color={blocked > 0 ? C.down : C.text} sub="blocked decisions" trend={riskSeries} />
          <Stat label="Screening hits" value={screeningHits} color={screeningHits > 0 ? C.down : C.up} sub="sanctions / watchlist" />
          <Stat label="Flagged in-flow" value={flagged} color={flagged > 0 ? C.warn : C.up} />
        </div>

        {/* Decisions */}
        <section>
          <SectionHead eyebrow="Payment stream" title="Screening decisions"
            right={`LATEST ${decisions.length} · ${total.toLocaleString()} TOTAL`} accent={ACCENT} />
          <Panel bodyPad={false}>
            <Table cols={['Transaction', 'Sender', 'Receiver', 'Amount', 'Risk', 'Decision']}>
              {decisions.length === 0 ? (
                <Empty cols={6}>{isOn ? 'Pipeline running — waiting for output…' : 'Start the pipeline to see decisions.'}</Empty>
              ) : decisions.slice(0, 14).map((row, i) => (
                <Row key={i}>
                  <Cell mono color={C.faint}>{row.transaction_id ?? '—'}</Cell>
                  <Cell mono color={C.dim}>{row.sender_account_id ?? '—'}</Cell>
                  <Cell mono color={C.dim}>{row.receiver_account_id ?? '—'}</Cell>
                  <Cell mono bold align="right" color={C.text}>{row.amount != null ? `₹${Number(row.amount).toLocaleString()}` : '—'}</Cell>
                  <Cell mono align="right" color={Number(row.risk_score) >= 0.5 ? C.down : C.dim}>
                    {row.risk_score != null ? Number(row.risk_score).toFixed(3) : '—'}
                  </Cell>
                  <Cell><Verdict v={row.decision ?? row.action_status} /></Cell>
                </Row>
              ))}
            </Table>
          </Panel>
        </section>

        {/* Detection performance — benchmarks converge as screening matures */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Panel title="Fraud detection quality" right="TARGETS">
            <BenchmarkList title="Detection quality targets">
              {QUALITY_BENCHMARKS.map((b) => <Bench key={b.label} b={b} progress={benchProgress} />)}
            </BenchmarkList>
          </Panel>
          <Panel title="Transaction latency" right="TARGETS">
            <BenchmarkList title="Latency targets">
              {LATENCY_BENCHMARKS.map((b) => <Bench key={b.label} b={b} progress={benchProgress} />)}
            </BenchmarkList>
          </Panel>
        </div>

        {/* Screening + Network */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Panel title="Sanctions & watchlist" right="O(1) LOOKUP" bodyPad={false}>
            <Table cols={['Transaction', 'Sender', 'Receiver', 'Snd', 'Rcv']}>
              {screened.length === 0 ? (
                <Empty cols={5}>No screening records yet.</Empty>
              ) : screened.slice(0, 10).map((row, i) => (
                <Row key={i}>
                  <Cell mono color={C.faint}>{row.transaction_id ?? '—'}</Cell>
                  <Cell mono color={C.dim}>{row.sender_account_id ?? '—'}</Cell>
                  <Cell mono color={C.dim}>{row.receiver_account_id ?? '—'}</Cell>
                  <Cell><Hit value={row.sender_screening_hit} /></Cell>
                  <Cell><Hit value={row.receiver_screening_hit} /></Cell>
                </Row>
              ))}
            </Table>
          </Panel>

          <Panel title="Velocity & behavior" right="PER-ACCOUNT WINDOWS" bodyPad={false}>
            <Table cols={velocity[0]
              ? Object.keys(velocity[0]).filter((k) => !isHiddenKey(k)).slice(0, 5).map((k) => k.replace(/_/g, ' '))
              : ['account', 'count', 'inflow', 'outflow', 'velocity']}>
              {velocity.length === 0 ? (
                <Empty cols={5}>No velocity features yet.</Empty>
              ) : velocity.slice(0, 10).map((row, i) => (
                <Row key={i}>
                  {Object.entries(row).filter(([k]) => !isHiddenKey(k)).slice(0, 5).map(([k, v]) => (
                    <Cell key={k} mono color={C.dim}>{fmtVal(k, v)}</Cell>
                  ))}
                </Row>
              ))}
            </Table>
          </Panel>
        </div>

        {/* Network graph */}
        <section>
          <SectionHead eyebrow="Transaction graph" title="Fan-in / fan-out structure" right={`${fanin.length + fanout.length} NODES`} accent={ACCENT} />
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {([
              { title: 'Fan-in · incoming links', data: fanin, accent: C.info },
              { title: 'Fan-out · outgoing links', data: fanout, accent: C.violet },
            ] as const).map(({ title, data, accent }) => (
              <Panel key={title} title={<span style={{ color: accent }}>{title}</span>} bodyPad={false}>
                <Table cols={data[0]
                  ? Object.keys(data[0]).filter((k) => !isHiddenKey(k)).slice(0, 4).map((k) => k.replace(/_/g, ' '))
                  : ['—', '—', '—', '—']}>
                  {data.length === 0 ? (
                    <Empty cols={4}>No data yet.</Empty>
                  ) : data.slice(0, 8).map((row, i) => (
                    <Row key={i}>
                      {Object.entries(row).filter(([k]) => !isHiddenKey(k)).slice(0, 4).map(([k, v]) => (
                        <Cell key={k} mono color={C.dim}>{fmtVal(k, v)}</Cell>
                      ))}
                    </Row>
                  ))}
                </Table>
              </Panel>
            ))}
          </div>
        </section>

        {/* Cumulative totals — real whole-run figures (not the 40-row window). */}
        <Panel title="Run totals" right="CUMULATIVE · WHOLE RUN" bodyPad={false}>
          <div className="grid grid-cols-2 md:grid-cols-5">
            {([
              ['Transactions scanned', total, C.text],
              ['Screened', counts.screened, C.text],
              ['Hard blocks', blocked, blocked > 0 ? C.down : C.text],
              ['Screening hits', screeningHits, screeningHits > 0 ? C.down : C.text],
              ['Flagged in-flow', flagged, flagged > 0 ? C.warn : C.text],
            ] as const).map(([label, value, color], i) => (
              <div key={label} className="px-5 py-4" style={{ borderLeft: i % 5 === 0 ? 'none' : `1px solid ${C.line}` }}>
                <p className="text-[9px] uppercase tracking-[0.1em] mb-1.5" style={{ fontFamily: MONO, color: C.faint }}>{label}</p>
                <p className="text-[20px] font-extrabold tabular-nums tracking-[-0.03em]" style={{ fontFamily: DISPLAY, color }}>
                  {value.toLocaleString()}
                </p>
              </div>
            ))}
          </div>
        </Panel>

        {!isOn && (
          <OfflineCTA accent={ACCENT} loading={loading} label="Pipeline is offline"
            desc="Start the pipeline to begin real-time AML monitoring, sanctions screening, and network graph analysis." onStart={start} />
        )}
      </Main>
      <Footer />
    </Shell>
  );
}
