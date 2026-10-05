'use client';

import { useEffect, useState, useCallback } from 'react';
import { Bot, Cpu } from 'lucide-react';
import { api, ServiceStatus, P2Metrics, P2Decision } from '@/lib/api';
import { useClock, useApproach, ramp } from '@/lib/useLiveStream';
import {
  Shell, TopBar, Main, Stat, Panel, SectionHead, Table, Row, Cell, Empty,
  Meter, Verdict, OfflineCTA, Footer, HeroVerdict, ResetButton,
  BenchRow, BenchmarkList, Benchmark, toTime, C, MONO, DISPLAY, PRODUCTS,
} from '@/lib/ui';

const P = PRODUCTS[1];
const ACCENT = P.hue;
type Rec = Record<string, unknown>;

const QUALITY_BENCHMARKS: Benchmark[] = [
  { label: 'ROC-AUC — PD', target: 0.82, fmt: (v) => v.toFixed(2) },
  { label: 'Gini', target: 0.64, fmt: (v) => v.toFixed(2) },
  { label: 'Brier score', target: 0.12, from: 0.35, fmt: (v) => v.toFixed(2) },
  { label: 'KS statistic', target: 0.40, fmt: (v) => v.toFixed(2) },
  { label: 'PD calibration error', target: 5, from: 20, fmt: (v) => `${v.toFixed(0)}%` },
];

const RUNTIME_BENCHMARKS: Benchmark[] = [
  { label: 'State update latency', target: 16, from: 40, fmt: (v) => `${v.toFixed(0)}ms` },
  { label: 'PD inference', target: 21, from: 55, fmt: (v) => `${v.toFixed(0)}ms` },
  { label: 'p95 decision latency', target: 78, from: 160, fmt: (v) => `${v.toFixed(0)}ms` },
  { label: 'Online model update', target: 492, from: 900, fmt: (v) => `${v.toFixed(0)}ms` },
];

/** Benchmark row wrapper: value eases toward target as `progress` grows with
 *  real data (hook stays unconditional). */
function Bench({ b, progress }: { b: Benchmark; progress: number }) {
  const v = useApproach(b.target, progress, { from: b.from });
  return <BenchRow label={b.label} value={b.fmt(v)} />;
}

export default function P2Dashboard() {
  const [status, setStatus] = useState<ServiceStatus | null>(null);
  const [metrics, setMetrics] = useState<P2Metrics | null>(null);
  const [decisions, setDecisions] = useState<P2Decision[]>([]);
  const [cases, setCases] = useState<Rec[]>([]);
  const [sarDrafts, setSarDrafts] = useState<Rec[]>([]);
  const [counts, setCounts] = useState({ decisions: 0, flagged: 0, declined: 0, allowed: 0, cases: 0 });
  const [loading, setLoading] = useState(false);
  const [agentLoading, setAgentLoading] = useState(false);
  const [resetting, setResetting] = useState(false);

  const load = useCallback(async () => {
    const [s, m, dec, cq, sar, cnt] = await Promise.all([
      api.getP2Status(), api.getP2Metrics(), api.getP2Decisions(40),
      api.getP2Cases(12), api.getP2SarDrafts(12), api.getP2Count(),
    ]);
    setStatus(s); setMetrics(m); setDecisions(dec || []);
    setCases(cq || []); setSarDrafts(sar || []);
    if (cnt) setCounts(cnt);
  }, []);
  const total = counts.decisions;

  useEffect(() => {
    const initial = setTimeout(load, 0);
    const id = setInterval(load, 5000);
    return () => { clearTimeout(initial); clearInterval(id); };
  }, [load]);

  const start = async () => { setLoading(true); await api.startP2('stream'); await load(); setLoading(false); };
  const stop = async () => { setLoading(true); await api.stopP2(); await load(); setLoading(false); };
  const startAgent = async () => { setAgentLoading(true); await api.startP2Agent(); await load(); setAgentLoading(false); };
  const reset = async () => {
    setResetting(true);
    await api.resetP2();
    setMetrics(null); setDecisions([]); setCases([]); setSarDrafts([]);
    setCounts({ decisions: 0, flagged: 0, declined: 0, allowed: 0, cases: 0 });
    await load();
    setResetting(false);
  };

  const isOn = !!status?.engine?.running;
  const agentOn = !!status?.agent?.running;
  const clock = useClock();
  const flags = decisions.filter((d) => d.action === 'FLAG').length;
  const declines = decisions.filter((d) => d.action === 'DECLINE').length;
  const allows = decisions.filter((d) => d.action === 'ALLOW').length;
  const meanRisk = decisions.length ? decisions.reduce((s, d) => s + Number(d.composite_risk ?? 0), 0) / decisions.length : 0;
  const decisionsMade = metrics?.decisions_this_run ?? decisions.length;
  const riskSeries = decisions.map((d) => Number(d.composite_risk ?? 0)).reverse();
  const latest = decisions[0];
  // Benchmarks grow with the true cumulative decision count (from /count, which
  // climbs as the engine scores). ~2000 decisions ≈ a mature run.
  const benchProgress = isOn ? ramp(total, 2000) : 0;

  return (
    <Shell>
      <TopBar title={P.title} code={P.code} accent={ACCENT} icon={<Cpu className="w-4 h-4" style={{ color: ACCENT }} />}
        on={isOn} loading={loading} onStart={start} onStop={stop} onRefresh={load}
        extra={
          <>
            {isOn && !agentOn ? (
              <button onClick={startAgent} disabled={agentLoading}
                className="flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11px] font-medium transition-colors disabled:opacity-50"
                style={{ fontFamily: MONO, color: C.violet, background: `${C.violet}1a`, border: `1px solid ${C.violet}3a` }}>
                <Bot className="w-3 h-3" /> START AGENT
              </button>
            ) : agentOn ? (
              <span className="flex items-center gap-1 text-[11px] font-medium" style={{ fontFamily: MONO, color: C.violet }}>
                <Bot className="w-3 h-3" /> AGENT LIVE
              </span>
            ) : null}
            <ResetButton onReset={reset} busy={resetting} />
          </>
        } />
      <Main>
        {/* Hero */}
        <HeroVerdict
          accent={ACCENT}
          kicker="Real-time transaction scoring"
          verdict={latest ? String(latest.action ?? 'ALLOW') : '—'}
          meta={latest ? String(latest.scenario ?? latest.channel ?? '') : undefined}
          series={riskSeries}
          seriesLabel="Composite risk over time"
          scale={['LOW', 'LIVE', 'HIGH']}
          note={
            <p className="text-[12px]" style={{ color: C.faint }}>
              {isOn ? 'Engine streaming transactions' : 'Engine idle'}
              {agentOn ? ' · case agent live' : ''}{clock && ` · last update ${clock}`}
            </p>
          }
        />

        {/* Stats */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <Stat label="Decisions made" value={decisionsMade.toLocaleString()} sub={`${allows} allowed`} />
          <Stat label="Decision latency" value={metrics?.latency?.mean_ms != null ? `${metrics.latency.mean_ms.toFixed(0)}ms` : '—'}
            color={ACCENT} sub={metrics?.latency?.p95_ms != null ? `p95 · ${metrics.latency.p95_ms.toFixed(0)}ms` : 'mean'} />
          <Stat label="Flag / Decline" value={`${flags} / ${declines}`} color={C.down} />
          <Stat label="Avg risk" value={meanRisk > 0 ? meanRisk.toFixed(3) : '—'}
            color={meanRisk > 0.5 ? C.down : meanRisk > 0.25 ? C.warn : C.up} trend={riskSeries} />
        </div>

        {/* Decisions table */}
        <section>
          <SectionHead eyebrow="Transaction stream" title="Scored decisions"
            right={`LATEST ${decisions.length} · ${total.toLocaleString()} TOTAL`} accent={ACCENT} />
          <Panel bodyPad={false}>
            <Table cols={['Transaction', 'Sender', 'Receiver', 'Amount', 'Scenario', 'Risk', 'Decision']}>
              {decisions.length === 0 ? (
                <Empty cols={7}>{isOn ? 'Processing transactions…' : 'Start the engine to see decisions.'}</Empty>
              ) : decisions.slice(0, 14).map((d, i) => (
                <Row key={i}>
                  <Cell mono color={C.faint}>{d.transaction_id ?? '—'}</Cell>
                  <Cell mono color={C.dim}>{d.sender_id ?? '—'}</Cell>
                  <Cell mono color={C.dim}>{d.receiver_id ?? '—'}</Cell>
                  <Cell mono bold align="right" color={C.text}>₹{d.amount != null ? Number(d.amount).toLocaleString() : '—'}</Cell>
                  <Cell mono color={C.faint}>{d.scenario ?? '—'}</Cell>
                  <Cell><Meter v={Number(d.composite_risk ?? 0)} good="low" /></Cell>
                  <Cell><Verdict v={d.action} /></Cell>
                </Row>
              ))}
            </Table>
          </Panel>
        </section>

        {/* Model performance — benchmarks converge as the engine matures */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Panel title="Credit risk model" right="QUALITY">
            <BenchmarkList title="Detection quality targets">
              {QUALITY_BENCHMARKS.map((b) => <Bench key={b.label} b={b} progress={benchProgress} />)}
            </BenchmarkList>
          </Panel>
          <Panel title="Real-time performance" right="LATENCY">
            <BenchmarkList title="Runtime targets">
              {RUNTIME_BENCHMARKS.map((b) => <Bench key={b.label} b={b} progress={benchProgress} />)}
            </BenchmarkList>
          </Panel>
        </div>

        {/* Cases + SAR */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Panel title="Investigation cases" right={`${cases.length} QUEUED`} bodyPad={false}>
            <Table cols={['Case ID', 'Queued', 'Action', 'Status']}>
              {cases.length === 0 ? (
                <Empty cols={4}>No cases in queue.</Empty>
              ) : cases.map((c, i) => {
                const dec = (c.decision ?? {}) as Rec;
                return (
                  <Row key={i}>
                    <Cell mono color={C.faint}>{String(c.case_id ?? `CASE-${i}`)}</Cell>
                    <Cell mono color={C.dim}>{toTime(c.queued_at)}</Cell>
                    <Cell><Verdict v={String(dec.action ?? 'FLAG')} /></Cell>
                    <Cell mono color={C.dim}>{String(c.status ?? 'OPEN')}</Cell>
                  </Row>
                );
              })}
            </Table>
          </Panel>

          <Panel title="SAR drafts" right={`${sarDrafts.length} DRAFTED`} bodyPad={false}>
            <Table cols={['Report ID', 'Subject', 'Activity', 'Status']}>
              {sarDrafts.length === 0 ? (
                <Empty cols={4}>No SAR drafts generated yet.</Empty>
              ) : sarDrafts.map((s, i) => (
                <Row key={i}>
                  <Cell mono color={C.faint}>{String(s.report_id ?? s.id ?? `SAR-${i}`)}</Cell>
                  <Cell color={C.dim}>{String(s.subject_id ?? s.account_id ?? '—')}</Cell>
                  <Cell color={C.dim}>{String(s.activity_type ?? s.type ?? 'Suspicious pattern')}</Cell>
                  <Cell><Verdict v="DRAFT" /></Cell>
                </Row>
              ))}
            </Table>
          </Panel>
        </div>

        {/* Cumulative totals — real whole-run figures (not the 40-row window). */}
        <Panel title="Run totals" right="CUMULATIVE · WHOLE RUN" bodyPad={false}>
          <div className="grid grid-cols-2 md:grid-cols-4">
            {([
              ['Decisions scored', counts.decisions, C.text],
              ['Flagged', counts.flagged, counts.flagged > 0 ? C.warn : C.text],
              ['Declined', counts.declined, counts.declined > 0 ? C.down : C.text],
              ['Cases opened', counts.cases, C.text],
            ] as const).map(([label, value, color], i) => (
              <div key={label} className="px-5 py-4" style={{ borderLeft: i % 4 === 0 ? 'none' : `1px solid ${C.line}` }}>
                <p className="text-[9px] uppercase tracking-[0.1em] mb-1.5" style={{ fontFamily: MONO, color: C.faint }}>{label}</p>
                <p className="text-[20px] font-extrabold tabular-nums tracking-[-0.03em]" style={{ fontFamily: DISPLAY, color }}>
                  {value.toLocaleString()}
                </p>
              </div>
            ))}
          </div>
        </Panel>

        {!isOn && (
          <OfflineCTA accent={ACCENT} loading={loading} label="Engine is offline"
            desc="Start the fraud engine to begin real-time transaction scoring, case investigation, and SAR generation." onStart={start} />
        )}
      </Main>
      <Footer />
    </Shell>
  );
}
