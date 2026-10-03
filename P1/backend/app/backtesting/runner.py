from time import perf_counter

from app.backtesting.evaluator import evaluate_backtest
from app.ingestion.simulator import MarketSimulator
from app.models.inference import predict
from app.risk.engine import RiskEngine
from app.streaming.windows import FeatureEngine


def run_backtest(events: int = 1000, seed: int = 42, runtime=None) -> dict:
    """Replay chronologically through the live feature, inference and risk code."""
    if runtime is None:
        from app.models.model_loader import load_runtime
        runtime = load_runtime()
    simulator = MarketSimulator(seed=seed)
    stream = list(simulator.events(events + 24))
    by_asset = {}
    for event in stream:
        by_asset.setdefault(event.asset, []).append(event)
    future_returns = {}
    for asset_events in by_asset.values():
        for index, event in enumerate(asset_events):
            future = asset_events[index + 5] if index + 5 < len(asset_events) else None
            future_returns[event.event_id] = (future.price / event.price - 1) if future else None

    feature_engine = FeatureEngine()
    risk_engine = RiskEngine()
    labels, scores, strategy_returns, latencies = [], [], [], []
    for event in stream[:events]:
        start = perf_counter()
        features = feature_engine.add_market(event)
        features["asset"] = event.asset
        probability, confidence, _ = predict(features, runtime)
        risk = risk_engine.evaluate(probability, confidence, features)
        latencies.append((perf_counter() - start) * 1000)
        actual = future_returns[event.event_id]
        if actual is None:
            continue
        labels.append(int(actual > 0))
        scores.append(probability)
        direction = 1 if risk.action == "BUY" else (-1 if risk.action == "SELL" else 0)
        allocation = risk.position_size / risk_engine.limits.max_position
        strategy_returns.append(direction * actual * allocation)
        risk_engine.record_pnl(direction * actual * allocation, risk.position_size)
    result = evaluate_backtest(labels, scores, strategy_returns, latencies)
    result.update({"events_processed": events, "model_version": runtime.version,
                   "feature_engine": "shared rolling event-time state"})
    return result
