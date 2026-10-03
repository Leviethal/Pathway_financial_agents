import { useCallback, useEffect, useState } from "react";
import { get, liveSocket, post } from "../services/api.js";

export function useDashboard() {
  const [metrics, setMetrics] = useState(null);
  const [signals, setSignals] = useState([]);
  const [features, setFeatures] = useState({});
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState("");
  const refresh = useCallback(async () => {
    try {
      const [m, s, f] = await Promise.all([get("/metrics"), get("/signals?limit=30"), get("/features")]);
      setMetrics(m); setSignals(s); setFeatures(f); setError("");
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
  return { metrics, signals, features, connected, error,
    simulate: () => post("/simulate", { events: 500, realtime: true }) };
}
