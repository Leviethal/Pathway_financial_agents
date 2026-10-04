import { useCallback, useEffect, useState } from "react";
import { get, liveSocket, post } from "../services/api.js";

export function useDashboard() {
  const [metrics, setMetrics] = useState(null);
  const [signals, setSignals] = useState([]);
  const [features, setFeatures] = useState({});
  const [proposals, setProposals] = useState([]);
  const [news, setNews] = useState([]);
  const [performance, setPerformance] = useState(null);
  const [config, setConfig] = useState(null);
  const [history, setHistory] = useState({ prices: [], signals: [] });
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState("");
  const refresh = useCallback(async () => {
    try {
      const [m, s, f, p, n, perf, cfg, h] = await Promise.all([get("/metrics"), get("/signals?limit=30"), get("/features"), get("/trade-proposals?limit=20"), get("/news?limit=20"), get("/performance"), get("/config"), get("/history?limit=300")]);
      setMetrics(m); setSignals(s); setFeatures(f); setProposals(p); setNews(n); setPerformance(perf); setConfig(cfg); setHistory(h); setError("");
    } catch (e) { setError(e.message); }
  }, []);
  useEffect(() => {
    refresh();
    const interval = setInterval(refresh, 5000);
    const stop = liveSocket((event) => {
      if (event.type === "prediction" && event.data?.prediction_id) setSignals((rows) => [event.data, ...rows.filter((row) => row.prediction_id !== event.data.prediction_id)].slice(0, 30));
      if (event.type === "outcome" || event.type === "news") refresh();
    }, setConnected);
    return () => { clearInterval(interval); stop(); };
  }, [refresh]);
  return { metrics, signals, features, proposals, news, performance, config, history, connected, error,
    simulate: () => post("/simulate", { events: 500, realtime: true }) };
}
