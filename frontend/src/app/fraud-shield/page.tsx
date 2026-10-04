'use client';

import { useEffect, useState, useCallback } from 'react';
import { ShieldAlert } from 'lucide-react';
import { api, ServiceStatus, P3DecisionRecord, P3ScreenedRecord } from '@/lib/api';
import {
  Shell, TopBar, Main, Stat, Panel, Card, SectionHead, Sparkline, Table, Row, Cell, Empty,
  Verdict, OfflineCTA, Footer, fmtVal, isHiddenKey, C, MONO, DISPLAY,
} from '@/lib/ui';

const ACCENT = C.down;
type Rec = Record<string, unknown>;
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
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    const [s, dec, scr, fi, fo, vel] = await Promise.all([
      api.getP3Status(), api.getP3Decisions(40), api.getP3Screened(40),
      api.getP3Fanin(20), api.getP3Fanout(20), api.getP3VelocityFeatures(20),
    ]);
    setStatus(s); setDecisions(dec || []); setScreened(scr || []);
    setFanin(fi || []); setFanout(fo || []); setVelocity(vel || []);
  }, []);

  useEffect(() => { load(); const id = setInterval(load, 5000); return () => clearInterval(id); }, [load]);

  const start = async () => { setLoading(true); await api.startP3(); await load(); setLoading(false); };
  const stop = async () => { setLoading(true); await api.stopP3(); await load(); setLoading(false); };

  const isOn = !!status?.running;
  const screeningHits = screened.filter((r) => truthy(r.screening_hit) || truthy(r.sender_screening_hit) || truthy(r.receiver_screening_hit)).length;
  const blocked = decisions.filter((d) => ['BLOCK', 'DECLINE', 'REJECT'].includes((d.decision ?? d.action_status ?? '').toUpperCase())).length;
  const flagged = decisions.filter((d) => truthy(d.screening_hit)).length;
  const riskSeries = decisions.map((d) => Number(d.risk_score ?? 0)).reverse();
  const latest = decisions[0];

  return (
    <Shell>
      <TopBar title="Fraud Shield" accent={ACCENT} icon={<ShieldAlert className="w-3.5 h-3.5" style={{ color: ACCENT }} />}
        on={isOn} loading={loading} onStart={start} onStop={stop} onRefresh={load} />
      <Main>
        {/* Hero */}
        <Card glow={ACCENT} className="p-6 md:p-7">
          <div className="grid grid-cols-1 lg:grid-cols-[1fr_1.1fr] gap-8 items-center">
            <div>
              <p className="text-[10px] tracking-[0.16em] uppercase mb-3" style={{ fontFamily: MONO, color: C.faint }}>AML monitoring</p>
              <div className="flex items-end gap-4 mb-3">
                <h2 className="text-[clamp(36px,4.6vw,52px)] font-extrabold leading-[0.95] tracking-[-0.045em]" style={{ fontFamily: DISPLAY }}>
                  {latest ? latest.decision ?? 'ALLOW' : '—'}
                </h2>
                {latest && <span className="mb-1.5 text-[13px]" style={{ color: C.dim }}>{latest.channel ?? ''}</span>}
              </div>
              <p className="text-[12px]" style={{ color: C.faint }}>
                {isOn ? 'Pipeline screening payments' : 'Pipeline idle'} · sanctions · structuring · network risk · last update {new Date().toLocaleTimeString()}
              </p>
            </div>
            <div className="rounded-xl p-4" style={{ background: C.panelHi, border: `1px solid ${C.border}` }}>
              <p className="text-[9px] tracking-[0.14em] uppercase mb-1" style={{ fontFamily: MONO, color: C.faint }}>Risk score over time</p>
              <Sparkline values={riskSeries} height={92} color={ACCENT} fill />
              <div className="flex justify-between text-[8px] tracking-[0.1em]" style={{ fontFamily: MONO, color: C.faint }}>
                <span>LOW</span><span>LIVE</span><span>HIGH</span>
              </div>
            </div>
          </div>
        </Card>

        {/* Stats */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <Stat label="Transactions scanned" value={decisions.length.toLocaleString()} />
          <Stat label="Hard blocks" value={blocked} color={blocked > 0 ? C.down : C.text} sub="blocked decisions" trend={riskSeries} />
          <Stat label="Screening hits" value={screeningHits} color={screeningHits > 0 ? C.down : C.up} sub="sanctions / watchlist" />
          <Stat label="Flagged in-flow" value={flagged} color={flagged > 0 ? C.warn : C.up} />
        </div>

        {/* Decisions */}
        <section>
          <SectionHead eyebrow="Payment stream" title="Screening decisions" right={`${decisions.length} ROWS`} />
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
          <SectionHead eyebrow="Transaction graph" title="Fan-in / fan-out structure" right={`${fanin.length + fanout.length} NODES`} />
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

        {!isOn && (
          <OfflineCTA accent={ACCENT} loading={loading} label="Pipeline is offline"
            desc="Start the pipeline to begin real-time AML monitoring, sanctions screening, and network graph analysis." onStart={start} />
        )}
      </Main>
      <Footer />
    </Shell>
  );
}
