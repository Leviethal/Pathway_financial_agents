import httpx
import asyncio
import websockets
from pathlib import Path
from fastapi import APIRouter, HTTPException, WebSocket
from typing import Dict, Any
from gateway.services.process_manager import manager
from gateway.services.reset import reset_dirs
from gateway.config import settings, P1_DIR

router = APIRouter(prefix="/api/p1", tags=["P1 Trading Agent"])

async def proxy_request(method: str, path: str, json_data: dict = None, params: dict = None):
    if not manager.is_running("p1"):
        raise HTTPException(status_code=503, detail="P1 is offline. Call /start first.")
    url = f"{settings.P1_BASE_URL}{path}"
    async with httpx.AsyncClient(timeout=30.0) as client:
        for attempt in range(4):
            try:
                response = await client.request(method, url, json=json_data, params=params)
                return response.json()
            except httpx.RequestError as exc:
                if attempt == 3:
                    raise HTTPException(status_code=502, detail=f"Proxy error: {exc}")
                await asyncio.sleep(1.5)

@router.post("/start")
async def start_p1():
    uvicorn_bin = settings.P1_UVICORN if Path(settings.P1_UVICORN).exists() else "uvicorn"
    backend_dir = str(P1_DIR / "backend")
    cmd = [uvicorn_bin, "app.main:app", "--host", settings.HOST, "--port", str(settings.P1_PORT), "--app-dir", backend_dir]
    return manager.start_service("p1", cmd, cwd=P1_DIR / "backend")

@router.post("/stop")
async def stop_p1(): return manager.stop_service("p1")

@router.post("/reset")
async def reset_p1():
    """Force-stop the engine, then clear trained model artifacts for a clean slate."""
    stopped = manager.stop_service("p1")
    result = reset_dirs([P1_DIR / "models" / "metadata", P1_DIR / "models" / "production"])
    return {"stopped": stopped, **result}

@router.get("/status")
async def status_p1(): return manager.get_status("p1")

@router.get("/health")
async def get_health(): return await proxy_request("GET", "/health")

@router.get("/logs")
async def get_p1_logs(lines: int = 50): return manager.get_logs("p1", lines)

@router.websocket("/ws/live")
async def websocket_proxy(websocket: WebSocket):
    await websocket.accept()
    if not manager.is_running("p1"):
        await websocket.close(code=1011, reason="P1 not running")
        return
    p1_ws_url = settings.P1_BASE_URL.replace("http://", "ws://") + "/ws/live"
    try:
        async with websockets.connect(p1_ws_url) as p1_ws:
            async def forward_to_client():
                try:
                    while True: await websocket.send_text(await p1_ws.recv())
                except Exception: pass
            async def forward_to_p1():
                try:
                    while True: await p1_ws.send(await websocket.receive_text())
                except Exception: pass
            
            task1 = asyncio.create_task(forward_to_client())
            task2 = asyncio.create_task(forward_to_p1())
            done, pending = await asyncio.wait([task1, task2], return_when=asyncio.FIRST_COMPLETED)
            for task in pending: task.cancel()
    except Exception as e:
        await websocket.close(code=1011, reason=f"Proxy error: {e}")

@router.post("/market")
async def post_market(body: Dict[str, Any]): return await proxy_request("POST", "/market", json_data=body)
@router.post("/news")
async def post_news(body: Dict[str, Any]): return await proxy_request("POST", "/news", json_data=body)
@router.post("/news/text")
async def post_news_text(body: Dict[str, Any]): return await proxy_request("POST", "/news/text", json_data=body)
@router.post("/filings")
async def post_filings(body: Dict[str, Any]): return await proxy_request("POST", "/filings", json_data=body)
@router.post("/ground-truth")
async def post_ground_truth(body: Dict[str, Any]): return await proxy_request("POST", "/ground-truth", json_data=body)
@router.get("/metrics")
async def get_metrics(): return await proxy_request("GET", "/metrics")
@router.get("/latency")
async def get_latency(): return await proxy_request("GET", "/latency")
@router.get("/model")
async def get_model_info(): return await proxy_request("GET", "/model")
@router.get("/signals")
async def get_signals(limit: int = 100): return await proxy_request("GET", "/signals", params={"limit": limit})
@router.get("/features")
async def get_features(): return await proxy_request("GET", "/features")
@router.get("/predictions")
async def get_predictions(limit: int = 100): return await proxy_request("GET", "/predictions", params={"limit": limit})
@router.get("/alerts")
async def get_alerts(limit: int = 100): return await proxy_request("GET", "/alerts", params={"limit": limit})
@router.get("/risk")
async def get_risk(): return await proxy_request("GET", "/risk")
@router.get("/learning")
async def get_learning(): return await proxy_request("GET", "/learning")
@router.get("/market")
async def get_market(): return await proxy_request("GET", "/market")
@router.get("/trade-proposals")
async def get_trade_proposals(limit: int = 100): return await proxy_request("GET", "/trade-proposals", params={"limit": limit})
@router.get("/news")
async def get_news(limit: int = 100): return await proxy_request("GET", "/news", params={"limit": limit})
@router.get("/performance")
async def get_performance(): return await proxy_request("GET", "/performance")
@router.get("/history")
async def get_history(asset: str = None, limit: int = 300): return await proxy_request("GET", "/history", params={k: v for k, v in {"asset": asset, "limit": limit}.items() if v is not None})
@router.get("/config")
async def get_config(): return await proxy_request("GET", "/config")
@router.post("/simulate")
async def post_simulate(body: Dict[str, Any]): return await proxy_request("POST", "/simulate", json_data=body)
@router.post("/backtest")
async def post_start_backtest(body: Dict[str, Any]): return await proxy_request("POST", "/backtest", json_data=body)
@router.get("/backtest")
async def get_backtest_result(): return await proxy_request("GET", "/backtest")
