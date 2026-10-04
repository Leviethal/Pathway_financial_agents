import asyncio
import logging
import random
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.routes import BacktestRequest, SimulationRequest, router as api_router
from app.api.websocket import live_connections
from app.config.settings import get_settings
from app.ingestion.simulator import MarketSimulator, delayed_outcome
from app.knowledge.knowledge_state import KnowledgeState
from app.learning.outcome import GroundTruth
from app.models.model_loader import load_runtime
from app.streaming.pipeline import PathwayMirror, PipelineService
from app.utils.logger import configure_logging

logger = logging.getLogger("financial_intelligence")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    runtime = await asyncio.to_thread(load_runtime)
    mirror = PathwayMirror()
    service = PipelineService(runtime, mirror)
    service.start()
    app.state.service = service
    app.state.knowledge = KnowledgeState()
    app.state.simulation_task = None
    app.state.backtest_task = None
    app.state.backtest_result = None

    async def run_simulation(request: SimulationRequest):
        seed = settings.simulator_seed if request.seed is None else request.seed
        simulator = MarketSimulator(settings.assets, seed)
        rng = random.Random(seed + 1)
        pending = []
        for index in range(request.events):
            event = simulator.next_event()
            result = service.process_market(event)
            live_connections.publish({"type": "prediction", "data": result})
            if index % 25 == 0:
                news = simulator.news_event(index)
                service.process_news(news)
                app.state.knowledge.add(news.asset, news.model_dump(mode="json"))
                live_connections.publish({"type": "news", "data": news.model_dump(mode="json")})
            if index % 50 == 25:
                company_event = simulator.company_event(index)
                service.process_news(company_event)
                app.state.knowledge.add(company_event.asset, company_event.model_dump(mode="json"))
                live_connections.publish({"type": "event", "data": company_event.model_dump(mode="json")})
            if result.get("prediction_id"):
                predicted_return = (result["prediction"] - 0.5) * 0.10
                pending.append((index + 3, result["prediction_id"], event.asset,
                                delayed_outcome(predicted_return, rng)))
            ready = [row for row in pending if row[0] <= index]
            pending = [row for row in pending if row[0] > index]
            for _, prediction_id, asset, actual in ready:
                outcome = await service.process_ground_truth(
                    GroundTruth(prediction_id=prediction_id, asset=asset, actual_value=actual)
                )
                live_connections.publish({"type": "outcome", "data": outcome})
            if request.realtime:
                await asyncio.sleep(settings.simulator_interval_ms / 1000)
            elif index % 25 == 24:
                await asyncio.sleep(0)
        for _, prediction_id, asset, actual in pending:
            outcome = await service.process_ground_truth(
                GroundTruth(prediction_id=prediction_id, asset=asset, actual_value=actual)
            )
            live_connections.publish({"type": "outcome", "data": outcome})

    async def run_backtest(request: BacktestRequest):
        from app.backtesting.runner import run_backtest
        app.state.backtest_result = await asyncio.to_thread(
            run_backtest, request.events, request.seed, service.runtime
        )

    app.state.run_simulation = run_simulation
    app.state.run_backtest = run_backtest
    logger.info("financial intelligence service ready", extra={"component": "startup",
                                                               "model_version": runtime.version})
    try:
        yield
    finally:
        task = app.state.simulation_task
        if task and not task.done():
            task.cancel()
        backtest = app.state.backtest_task
        if backtest and not backtest.done():
            backtest.cancel()
        await service.stop()


app = FastAPI(title="Selective Adaptive Streaming Intelligence", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["*"])
app.include_router(health_router)
app.include_router(api_router)


@app.websocket("/ws/live")
async def live(websocket: WebSocket):
    queue = await live_connections.connect(websocket)
    try:
        while True:
            payload = await queue.get()
            await websocket.send_json(payload)
            queue.task_done()
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        live_connections.disconnect(queue)
