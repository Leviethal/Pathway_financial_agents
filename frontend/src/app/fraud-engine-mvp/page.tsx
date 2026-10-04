'use client';

import { useEffect, useState, useCallback } from 'react';
import { Bot, Cpu } from 'lucide-react';
import { api, ServiceStatus, P2Metrics, P2Decision } from '@/lib/api';
import { useClock } from '@/lib/useLiveStream';
import {
  Shell, TopBar, Main, Stat, Panel, SectionHead, Table, Row, Cell, Empty,
  Meter, Verdict, OfflineCTA, Footer, HeroVerdict, toTime, C, MONO, PRODUCTS,
} from '@/lib/ui';

const P = PRODUCTS[1];
const ACCENT = P.hue;
type Rec = Record<string, unknown>;

export default function P2Dashboard() {
  const [status, setStatus] = useState<ServiceStatus | null>(null);
  const [metrics, setMetrics] = useState<P2Metrics | null>(null);
  const [decisions, setDecisions] = useState<P2Decision[]>([]);
  const [cases, setCases] = useState<Rec[]>([]);
  const [sarDrafts, setSarDrafts] = useState<Rec[]>([]);
  const [loading, setLoading] = useState(false);
  const [agentLoading, setAgentLoading] = useState(false);

  const load = useCallback(async () => {
    const [s, m, dec, cq, sar] = await Promise.all([
      api.getP2Status(), api.getP2Metrics(), api.getP2Decisions(40),
      api.getP2Cases(12), api.getP2SarDrafts(12),
    ]);
    setStatus(s); setMetrics(m); setDecisions(dec || []);
    setCases(cq || []); setSarDrafts(sar || []);
  }, []);

  useEffect(() => { load(); const id = setInterval(load, 5000); return () => clearInterval(id); }, [load]);

  const start = async () => { setLoading(true); await api.startP2('stream'); await load(); setLoading(false); };
  const stop = async () => { setLoading(true); await api.stopP2(); await load(); setLoading(false); };
  const startAgent = async () => { setAgentLoading(true); await api.startP2Agent(); await load(); setAgentLoading(false); };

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

  return (
    <Shell>
      <TopBar title={P.title} code={P.code} accent={ACCENT} icon={<Cpu className="w-4 h-4" style={{ color: ACCENT }} />}
        on={isOn} loading={loading} onStart={start} onStop={stop} onRefresh={load}
        extra={
          isOn && !agentOn ? (
            <button onClick={startAgent} disabled={agentLoading}
              className="flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11px] font-medium transition-colors disabled:opacity-50"
              style={{ fontFamily: MONO, color: C.violet, background: `${C.violet}1a`, border: `1px solid ${C.violet}3a` }}>
              <Bot className="w-3 h-3" /> START AGENT
            </button>
          ) : agentOn ? (
            <span className="flex items-center gap-1 text-[11px] font-medium" style={{ fontFamily: MONO, color: C.violet }}>
              <Bot className="w-3 h-3" /> AGENT LIVE
            </span>
          ) : null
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
          <SectionHead eyebrow="Transaction stream" title="Scored decisions" right={`${decisions.length} ROWS`} accent={ACCENT} />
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

        {!isOn && (
          <OfflineCTA accent={ACCENT} loading={loading} label="Engine is offline"
            desc="Start the fraud engine to begin real-time transaction scoring, case investigation, and SAR generation." onStart={start} />
        )}
      </Main>
      <Footer />
    </Shell>
  );
}
