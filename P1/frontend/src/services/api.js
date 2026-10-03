const API = import.meta.env.VITE_API_URL || "http://localhost:8000";

export async function get(path) {
  const response = await fetch(`${API}${path}`);
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
  return response.json();
}

export async function post(path, body) {
  const response = await fetch(`${API}${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!response.ok) throw new Error((await response.text()) || `${response.status}`);
  return response.json();
}

export function liveSocket(onMessage, onStatus) {
  const url = `${API.replace(/^http/, "ws")}/ws/live`;
  let socket; let stopped = false; let delay = 500; let timer;
  const connect = () => {
    if (stopped) return;
    socket = new WebSocket(url);
    socket.onopen = () => { delay = 500; onStatus(true); };
    socket.onmessage = (message) => { try { onMessage(JSON.parse(message.data)); } catch {} };
    socket.onclose = () => { onStatus(false); if (!stopped) { timer = setTimeout(connect, delay); delay = Math.min(delay * 2, 10000); } };
    socket.onerror = () => socket.close();
  };
  connect();
  return () => { stopped = true; clearTimeout(timer); socket?.close(); };
}
