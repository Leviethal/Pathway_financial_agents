import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel, Field

from app.ingestion.filings import FilingEvent
from app.ingestion.market import MarketEvent
from app.ingestion.news import NewsEvent
from app.knowledge.llm import interpret_text
from app.learning.outcome import GroundTruth
from app.api.websocket import live_connections

router = APIRouter()


class SimulationRequest(BaseModel):
    events: int = Field(default=500, ge=1, le=100_000)
    realtime: bool = False
    seed: int | None = None


class BacktestRequest(BaseModel):
    events: int = Field(default=1000, ge=10, le=100_000)
    seed: int = 42


class TextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=100_000)
    assets: list[str] = Field(default_factory=list)
    source: str = "news"


def service_for(request: Request):
    service = getattr(request.app.state, "service", None)
    if service is None:
        raise HTTPException(status_code=503, detail="pipeline is starting")
    return service


@router.post("/market")
async def market_event(event: MarketEvent, request: Request):
    result = service_for(request).process_market(event)
    live_connections.publish({"type": "prediction", "data": result})
    return result


@router.post("/news")
async def news_event(event: NewsEvent, request: Request):
    result = service_for(request).process_news(event)
    request.app.state.knowledge.add(event.asset, {**event.model_dump(mode="json"), **result})
    live_connections.publish({"type": "news", "data": result})
    return result


async def _extract_text(request: Request, body: TextRequest):
    service = request.app.state.service
    knowledge = await interpret_text(body.text, body.assets or service.settings.assets, body.source)
    timestamp = datetime.now(timezone.utc)
    emitted = []
    for asset in knowledge.get("assets", []):
        event = NewsEvent(timestamp=timestamp, asset=str(asset),
                          sentiment=float(knowledge.get("sentiment", 0)),
                          importance=float(knowledge.get("importance", 0.5)),
                          source=body.source, text=knowledge.get("summary", body.text[:280]))
        data = service.process_news(event)
        stored = {**knowledge, **event.model_dump(mode="json"), **data}
        request.app.state.knowledge.add(event.asset, stored)
        emitted.append(stored)
        live_connections.publish({"type": "knowledge", "data": stored})
    return emitted


@router.post("/news/text", status_code=202)
async def ingest_text(body: TextRequest, request: Request, background: BackgroundTasks):
    background.add_task(_extract_text, request, body)
    return {"accepted": True, "mode": "asynchronous"}


@router.post("/filings", status_code=202)
async def ingest_filing(body: FilingEvent, request: Request, background: BackgroundTasks):
    text = TextRequest(text=body.text, assets=[body.asset], source=body.source)
    background.add_task(_extract_text, request, text)
    return {"accepted": True, "asset": body.asset, "mode": "asynchronous"}


@router.post("/ground-truth")
async def ground_truth(body: GroundTruth, request: Request):
    result = await service_for(request).process_ground_truth(body)
    live_connections.publish({"type": "outcome", "data": result})
    return result


@router.post("/simulate", status_code=202)
async def simulate(body: SimulationRequest, request: Request):
    task = getattr(request.app.state, "simulation_task", None)
    if task is not None and not task.done():
        raise HTTPException(status_code=409, detail="simulation already running")
    request.app.state.simulation_task = asyncio.create_task(
        request.app.state.run_simulation(body), name="market-simulator"
    )
    return {"started": True, "events": body.events}


@router.get("/metrics")
async def metrics(request: Request):
    return service_for(request).snapshot()


@router.get("/latency")
async def latency(request: Request):
    return service_for(request).latency.snapshot()


@router.get("/model")
async def model(request: Request):
    runtime = service_for(request).runtime
    return {"version": runtime.version, "metrics": runtime.metrics}


@router.get("/signals")
async def signals(request: Request, limit: int = 100):
    return list(service_for(request).predictions)[:max(0, min(limit, 1000))]


@router.get("/market")
async def market(request: Request):
    service = service_for(request)
    return {asset: service.features.snapshot(asset) for asset in service.features.active_assets()}


@router.get("/trade-proposals")
async def trade_proposals(request: Request, limit: int = 100):
    return list(service_for(request).trade_proposals)[:max(0, min(limit, 1000))]


@router.get("/news")
async def news(request: Request, limit: int = 100):
    knowledge = getattr(request.app.state, "knowledge", None)
    return knowledge.recent(limit=max(0, min(limit, 1000))) if knowledge else []


@router.get("/performance")
async def performance(request: Request):
    service = service_for(request)
    return {"pnl": sum(float(row.get("pnl", 0)) for row in service.outcomes),
            "trades": len(service.outcomes),
            "win_rate": (sum(float(row.get("pnl", 0)) > 0 for row in service.outcomes) / len(service.outcomes)
                         if service.outcomes else 0.0),
            "outcomes": list(service.outcomes)[:100]}


@router.get("/history")
async def history(request: Request, asset: str | None = None, limit: int = 300):
    service = service_for(request)
    cap = max(0, min(limit, 1000))
    prices = [row for row in service.price_history if asset is None or row["asset"] == asset.upper()]
    scores = [row for row in service.signal_history if asset is None or row["asset"] == asset.upper()]
    return {"prices": prices[:cap], "signals": scores[:cap]}


@router.get("/config")
async def config(request: Request):
    settings = service_for(request).settings
    return {"buy_threshold": settings.buy_threshold, "sell_threshold": settings.sell_threshold,
            "exit_threshold": settings.exit_threshold, "decision_cooldown_events": settings.decision_cooldown_events,
            "horizon_weights": {"short": settings.short_horizon_weight, "long": settings.long_horizon_weight},
            "model_weight": settings.model_weight, "momentum_weight": settings.momentum_weight,
            "sentiment_weight": settings.sentiment_weight, "simulated_data": settings.environment != "production"}


@router.get("/features")
async def features(request: Request):
    service = service_for(request)
    return {asset: service.features.snapshot(asset) for asset in service.features.active_assets()}


@router.get("/predictions")
async def predictions(request: Request, limit: int = 100):
    return service_for(request).ledger.pending(max(0, min(limit, 1000)))


@router.get("/alerts")
async def alerts(request: Request, limit: int = 100):
    return list(service_for(request).alerts)[:max(0, min(limit, 1000))]


@router.get("/risk")
async def risk(request: Request):
    service = service_for(request)
    return {"exposure": service.risk.exposure, "drawdown": service.risk.drawdown,
            "limits": service.risk.limits.__dict__}


@router.get("/learning")
async def learning(request: Request):
    service = service_for(request)
    return {"ledger": service.ledger.counts(), "drift": service.drift.snapshot(),
            "updates": service.updater.snapshot(), "outcomes": list(service.outcomes)[:100]}


@router.post("/backtest", status_code=202)
async def start_backtest(body: BacktestRequest, request: Request):
    task = getattr(request.app.state, "backtest_task", None)
    if task is not None and not task.done():
        raise HTTPException(status_code=409, detail="backtest already running")
    request.app.state.backtest_task = asyncio.create_task(
        request.app.state.run_backtest(body), name="backtest-worker"
    )
    return {"started": True, "events": body.events}


@router.get("/backtest")
async def backtest_result(request: Request):
    return getattr(request.app.state, "backtest_result", None) or {"status": "not_run"}
