import { useState } from "react";
import { useDashboard } from "./hooks/useDashboard.js";

const fmt = (value, digits = 2) => value == null ? "—" : Number(value).toFixed(digits);
function Stat({ label, value, sub, tone = "" }) { return <article className={`stat ${tone}`}><span>{label}</span><strong>{value}</strong><small>{sub}</small></article>; }

function Sparkline({ rows }) {
  const values = rows.slice(0, 24).reverse().map((row) => Number(row.prediction));
  if (!values.length) return <div className="spark-empty">Waiting for events</div>;
  const points = values.map((v, i) => `${i * 300 / Math.max(values.length - 1, 1)},${68 - Math.max(0, Math.min(1, v)) * 60}`).join(" ");
  return <svg viewBox="0 0 300 72" className="spark" aria-label="recent prediction probabilities"><polyline points={points} /></svg>;
}

export default function App() {
  const { metrics, signals, features, connected, error, simulate } = useDashboard();
  const [working, setWorking] = useState(false); const [toast, setToast] = useState("");
  async function startSimulation() { setWorking(true); setToast(""); try { await simulate(); setToast("Simulation started. New events are arriving live."); } catch (e) { setToast(`Could not start simulation: ${e.message}`); } finally { setWorking(false); } }
  const learning = metrics?.learning || {};
  return <main className="shell">
    <header className="topbar"><div className="brand-mark">SF</div><div><div className="eyebrow">STREAMING INTELLIGENCE</div><h1>Signal Foundry</h1></div><div className={`connection ${connected ? "online" : "offline"}`}><i />{connected ? "LIVE CONNECTION" : "RECONNECTING"}</div><button className="primary" disabled={working} onClick={startSimulation}>{working ? "Starting…" : "Run simulator"}</button></header>
    {(error || toast) && <div className={error ? "notice error" : "notice"}>{error || toast}</div>}
    <section className="intro"><div><p className="eyebrow">MARKET PULSE / OVERVIEW</p><h2>Predict continuously.<br/><em>Learn selectively.</em></h2><p className="muted">Streaming signals with delayed-label learning and asynchronous event intelligence.</p></div><div className="hero-chart"><div className="chart-label">RECENT MODEL CONFIDENCE</div><Sparkline rows={signals}/><div className="chart-foot"><span>LOW</span><span>RECENT PREDICTIONS</span><span>HIGH</span></div></div></section>
    <section className="stats-grid"><Stat label="EVENTS / SEC" value={fmt(metrics?.events_per_second, 1)} sub={`${metrics?.market_events || 0} market events`}/><Stat label="P95 HOT PATH" value={`${fmt(metrics?.latency?.p95_ms)} ms`} sub={`p50 ${fmt(metrics?.latency?.p50_ms)} · p99 ${fmt(metrics?.latency?.p99_ms)} ms`} tone="blue"/><Stat label="OUTCOME ACCURACY" value={metrics?.accuracy == null ? "—" : `${fmt(metrics.accuracy * 100, 1)}%`} sub={`${metrics?.ground_truth || 0} delayed labels`} tone="green"/><Stat label="MODEL VERSION" value={metrics?.model?.version || "Loading"} sub="Production model · XGBoost" tone="violet"/></section>
    <div className="section-heading"><div><p className="eyebrow">LIVE STATE</p><h3>Asset feature state</h3></div><span className="count">{Object.keys(features).length} ASSETS</span></div>
    <section className="asset-grid">{Object.entries(features).length ? Object.entries(features).map(([asset, f]) => <article className="asset-card" key={asset}><div className="asset-head"><strong>{asset}</strong><span className="pill">STREAMING</span></div><div className="price">${fmt(f.price)}</div><div className="asset-metrics"><div><small>5m return</small><b className={f.return_5m >= 0 ? "positive" : "negative"}>{(100 * (f.return_5m || 0)).toFixed(2)}%</b></div><div><small>5m volume</small><b>{Math.round(f.volume_5m || 0).toLocaleString()}</b></div><div><small>News tone</small><b>{fmt(f.news_sentiment_5m)}</b></div><div><small>Anomaly</small><b>{fmt(f.anomaly_score)}</b></div></div></article>) : <div className="empty">Start the simulator to populate rolling feature state.</div>}</section>
    <div className="lower-grid"><section className="panel"><div className="section-heading"><div><p className="eyebrow">PREDICTION LEDGER</p><h3>Latest signals</h3></div><span className="count">{signals.length} RECENT</span></div><div className="table-wrap"><table><thead><tr><th>Asset</th><th>Signal</th><th>Confidence</th><th>Risk</th><th>Model</th></tr></thead><tbody>{signals.slice(0, 12).map((row) => <tr key={row.prediction_id}><td className="asset-name">{row.asset}</td><td><span className={`action ${row.action?.toLowerCase()}`}>{row.action}</span></td><td>{fmt(row.confidence * 100, 1)}%</td><td>{row.approved ? "Approved" : (row.risk_reasons?.[0] || "Held")}</td><td>{row.model_version}</td></tr>)}</tbody></table>{!signals.length && <div className="empty">No predictions yet.</div>}</div></section>
      <section className="panel"><div className="section-heading"><div><p className="eyebrow">DELAYED-LABEL LEARNING</p><h3>Update gate</h3></div><span className={`pill ${metrics?.drift?.drift_detected ? "warning" : ""}`}>{metrics?.drift?.drift_detected ? "DRIFT" : "STABLE"}</span></div><div className="learning-list">{[["Pending ground truth", metrics?.ledger?.pending ?? 0],["Correct predictions", learning.correct_predictions ?? 0],["Incorrect predictions", learning.incorrect_predictions ?? 0],["Skipped updates", learning.skipped_updates ?? 0],["Triggered / promoted", `${learning.triggered ?? 0} / ${learning.promoted ?? 0}`],["Drift score", fmt(metrics?.drift?.drift_score, 3)]].map(([label, value]) => <div key={label}><span>{label}</span><b>{value}</b></div>)}</div><p className="fineprint">Predictions are never used as labels. Candidate models train only on delayed outcomes.</p></section></div>
    <footer><span>SELECTIVE ADAPTIVE STREAMING INTELLIGENCE</span><span>Async knowledge path stays outside the hot path.</span></footer>
  </main>;
}
