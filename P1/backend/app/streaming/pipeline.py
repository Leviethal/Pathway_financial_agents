"""Pathway event-time feature mirror fed through nonblocking Python subjects.

The synchronous hot path maintains the same bounded rolling state for immediate
inference. This Pathway dataflow provides incrementally updated window tables
for stream inspection and downstream analytics without doing disk I/O per event.
"""

from datetime import datetime, timedelta
from importlib import metadata
from queue import Full, Queue
import sys
from threading import Event, Thread
from threading import Lock
from collections import deque
from time import monotonic, perf_counter
from uuid import uuid4

from app.config.settings import get_settings
from app.hypotheses.generator import generate_hypothesis
from app.learning.drift import ErrorDriftDetector
from app.learning.error import evaluate_prediction
from app.learning.prediction_ledger import PredictionLedger
from app.learning.update_gate import UpdateGate
from app.models.inference import PredictionResult, predict
from app.models.model_loader import ModelRuntime
from app.models.online_update import AsyncModelUpdater
from app.models.registry import ModelRegistry
from app.risk.engine import RiskEngine
from app.risk.limits import RiskLimits
from app.streaming.windows import FeatureEngine
from app.utils.timers import LatencyTracker


class PathwayMirror:
    def __init__(self, queue_size: int = 10000):
        self._market_queue: Queue = Queue(maxsize=queue_size)
        self._news_queue: Queue = Queue(maxsize=queue_size)
        self._stop = Event()
        self._thread: Thread | None = None
        self.started = False
        self.error: str | None = None
        self.latest: dict[str, dict] = {}
        self.submitted = 0
        self.output_updates = 0
        self.market_input_updates = 0
        self.news_input_updates = 0
        self.module_file: str | None = None
        self.version: str | None = None
        self.schema_available = False
        self._pending_lock = Lock()
        self._pending_market: dict[str, tuple[object, object, Event, dict]] = {}
        self._pending_news: dict[str, tuple[object, object, Event, dict]] = {}

    def _dispatch(self, channel: str, event, processor, timeout: float = 5.0):
        if self.error:
            raise RuntimeError(f"Pathway is unavailable: {self.error}")
        if not self.started:
            raise RuntimeError("Pathway graph has not started")
        done = Event()
        result: dict = {}
        pending = self._pending_market if channel == "market" else self._pending_news
        with self._pending_lock:
            pending[event.event_id] = (event, processor, done, result)
        submitted = self.submit_market(event) if channel == "market" else self.submit_news(event)
        if not submitted:
            with self._pending_lock:
                pending.pop(event.event_id, None)
            raise RuntimeError(f"Pathway {channel} input queue is full")
        if not done.wait(timeout):
            with self._pending_lock:
                pending.pop(event.event_id, None)
            raise TimeoutError(f"Pathway did not process {channel} event {event.event_id} within {timeout}s")
        if "error" in result:
            raise RuntimeError(f"Pathway downstream processing failed: {result['error']}")
        return result["value"]

    def process_market(self, event, processor):
        return self._dispatch("market", event, processor)

    def process_news(self, event, processor):
        return self._dispatch("news", event, processor)

    def submit_market(self, event) -> bool:
        try:
            self._market_queue.put_nowait({
                "event_id": event.event_id, "timestamp": event.timestamp,
                "asset": event.asset, "price": float(event.price), "volume": float(event.volume),
            })
            self.submitted += 1
            return True
        except Full:
            return False

    def submit_news(self, event) -> bool:
        try:
            self._news_queue.put_nowait({
                "event_id": event.event_id, "timestamp": event.timestamp, "asset": event.asset,
                "sentiment": float(event.sentiment), "importance": float(event.importance),
            })
            self.submitted += 1
            return True
        except Full:
            return False

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = Thread(target=self._run, name="pathway-feature-stream", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        try:
            import pathway as pw
            graph_id = uuid4().hex[:10]
            self.module_file = getattr(pw, "__file__", None)
            try:
                self.version = getattr(pw, "__version__", None) or metadata.version("pathway")
            except metadata.PackageNotFoundError:
                self.version = getattr(pw, "__version__", None)
            self.schema_available = hasattr(pw, "Schema")
            if not self.schema_available:
                raise RuntimeError(
                    f"Imported non-runtime Pathway module at {self.module_file!r} "
                    f"(version {self.version!r}); Pathway Schema is missing. "
                    "Run the backend in Linux/WSL with the real Pathway package."
                )

            class MarketSchema(pw.Schema):
                event_id: str
                timestamp: pw.DateTimeUtc
                asset: str
                price: float
                volume: float

            class NewsSchema(pw.Schema):
                event_id: str
                timestamp: pw.DateTimeUtc
                asset: str
                sentiment: float
                importance: float

            mirror = self

            class MarketSubject(pw.io.python.ConnectorSubject):
                def run(self):
                    while not mirror._stop.is_set():
                        try:
                            row = mirror._market_queue.get(timeout=0.1)
                        except Exception:
                            continue
                        if row is None:
                            break
                        self.next(**row)

            class NewsSubject(pw.io.python.ConnectorSubject):
                def run(self):
                    while not mirror._stop.is_set():
                        try:
                            row = mirror._news_queue.get(timeout=0.1)
                        except Exception:
                            continue
                        if row is None:
                            break
                        self.next(**row)

            market = pw.io.python.read(MarketSubject(), schema=MarketSchema,
                                       autocommit_duration_ms=20, name=f"market-events-{graph_id}", max_backlog_size=2000)
            news = pw.io.python.read(NewsSubject(), schema=NewsSchema,
                                     autocommit_duration_ms=50, name=f"news-events-{graph_id}", max_backlog_size=500)
            market_features = build_market_windows(market)
            news_features = build_news_windows(news)
            combined = market_features.join(
                news_features,
                market_features.asset == news_features.asset,
                market_features.window_end == news_features.window_end,
                how=pw.JoinMode.LEFT,
            ).select(
                *pw.left,
                news_sentiment_5m=pw.coalesce(pw.right.news_sentiment_5m, 0.0),
                news_count_5m=pw.coalesce(pw.right.news_count_5m, 0),
            )

            class LatestObserver(pw.io.python.ConnectorObserver):
                def on_change(self, key, row, time, is_addition):
                    if is_addition:
                        mirror.latest[str(row.get("asset"))] = dict(row)
                        mirror.output_updates += 1

            class MarketObserver(pw.io.python.ConnectorObserver):
                def on_change(self, key, row, time, is_addition):
                    if not is_addition:
                        return
                    event_id = str(row.get("event_id"))
                    with mirror._pending_lock:
                        pending = mirror._pending_market.pop(event_id, None)
                    if pending is None:
                        return
                    source_event, processor, done, result = pending
                    try:
                        result["value"] = processor(source_event)
                        mirror.market_input_updates += 1
                    except Exception as exc:
                        result["error"] = f"{type(exc).__name__}: {exc}"
                    finally:
                        done.set()

            class NewsObserver(pw.io.python.ConnectorObserver):
                def on_change(self, key, row, time, is_addition):
                    if not is_addition:
                        return
                    event_id = str(row.get("event_id"))
                    with mirror._pending_lock:
                        pending = mirror._pending_news.pop(event_id, None)
                    if pending is None:
                        return
                    source_event, processor, done, result = pending
                    try:
                        result["value"] = processor(source_event)
                        mirror.news_input_updates += 1
                    except Exception as exc:
                        result["error"] = f"{type(exc).__name__}: {exc}"
                    finally:
                        done.set()

            # Decisions are released only by these observers after Pathway's
            # incremental input tables have accepted the corresponding rows.
            pw.io.python.write(market.select(*pw.this), MarketObserver(), name=f"market-decision-input-{graph_id}")
            pw.io.python.write(news.select(*pw.this), NewsObserver(), name=f"news-decision-input-{graph_id}")
            pw.io.python.write(combined, LatestObserver(), name=f"feature-state-{graph_id}")
            self.started = True
            pw.run(monitoring_level=pw.MonitoringLevel.NONE)
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"
            self.started = False

    def stop(self, timeout: float = 2.0) -> None:
        self._stop.set()
        for queue in (self._market_queue, self._news_queue):
            try:
                queue.put_nowait(None)
            except Full:
                pass
        if self._thread:
            self._thread.join(timeout)


def _window_reduce(table, duration: int, hop: int, prefix: str):
    import pathway as pw
    window = pw.temporal.sliding(hop=timedelta(seconds=hop), duration=timedelta(seconds=duration))
    return table.windowby(
        table.timestamp, window=window, instance=table.asset,
        behavior=pw.temporal.common_behavior(cutoff=timedelta(seconds=max(600, duration * 3))),
    ).reduce(
        asset=pw.this._pw_instance,
        window_start=pw.this._pw_window_start,
        window_end=pw.this._pw_window_end,
        price=pw.reducers.avg(pw.this.price),
        volume=pw.reducers.sum(pw.this.volume),
        event_count=pw.reducers.count(),
    )


def build_market_windows(table):
    """Compute event-time price/volume state at 5s, 30s and 5m horizons."""
    import pathway as pw
    windows = [_window_reduce(table, duration, hop, str(duration))
               for duration, hop in ((5, 1), (30, 5), (300, 30))]
    joined = windows[0].join(
        windows[1], windows[0].asset == windows[1].asset,
        windows[0].window_end == windows[1].window_end, how=pw.JoinMode.LEFT,
    ).select(
        asset=pw.left.asset, window_end=pw.left.window_end,
        price_5s=pw.left.price, volume_5s=pw.left.volume,
        price_30s=pw.right.price, volume_30s=pw.right.volume,
    )
    return joined.join(
        windows[2], joined.asset == windows[2].asset,
        joined.window_end == windows[2].window_end, how=pw.JoinMode.LEFT,
    ).select(
        *pw.left, price_5m=pw.right.price, volume_5m=pw.right.volume,
    )


def build_news_windows(table):
    import pathway as pw
    window = pw.temporal.sliding(hop=timedelta(seconds=30), duration=timedelta(minutes=5))
    return table.windowby(
        table.timestamp, window=window, instance=table.asset,
        behavior=pw.temporal.common_behavior(cutoff=timedelta(minutes=15)),
    ).reduce(
        asset=pw.this._pw_instance,
        window_end=pw.this._pw_window_end,
        news_sentiment_5m=pw.reducers.avg(pw.this.sentiment),
        news_count_5m=pw.reducers.count(),
    )


class PipelineService:
    """Low-latency prediction path plus independent delayed-label workers."""

    def __init__(self, runtime: ModelRuntime, pathway_mirror: PathwayMirror | None = None):
        self.settings = get_settings()
        self.runtime = runtime
        self.pathway = pathway_mirror
        self.features = FeatureEngine()
        self.risk = RiskEngine(RiskLimits(
            confidence_threshold=self.settings.confidence_threshold,
            max_position=self.settings.max_position,
            max_exposure=self.settings.max_exposure,
            max_volatility=self.settings.max_volatility,
            max_drawdown=self.settings.max_drawdown,
        ))
        self.ledger = PredictionLedger(self.settings.ledger_retention)
        self.drift = ErrorDriftDetector(self.settings.drift_threshold)
        self.update_gate = UpdateGate(self.settings.update_threshold,
                                      self.settings.forced_update_interval)
        self.updater = AsyncModelUpdater(runtime, ModelRegistry(), on_promotion=self.update_gate.mark_updated)
        self.latency = LatencyTracker()
        self.feature_latency = LatencyTracker()
        self.inference_latency = LatencyTracker()
        self.risk_latency = LatencyTracker()
        self.predictions = deque(maxlen=1000)
        self.alerts = deque(maxlen=1000)
        self.outcomes = deque(maxlen=2000)
        self.started_at = monotonic()
        self.market_event_count = 0
        self.news_event_count = 0
        self.ground_truth_count = 0
        self.correct_predictions = 0
        self.skipped_updates = 0
        self.last_event_time = monotonic()
        self.dropped_pathway_events = 0
        self._recent_events = deque(maxlen=1000)
        self._temporal_scores = {}
        self._asset_decisions = {}
        self.trade_proposals = deque(maxlen=1000)
        self.price_history = deque(maxlen=1000)
        self.signal_history = deque(maxlen=1000)

    def start(self) -> None:
        self.updater.start()
        if self.pathway:
            self.pathway.start()

    async def stop(self) -> None:
        await self.updater.stop()
        if self.pathway:
            self.pathway.stop()

    def process_market(self, event) -> dict:
        if not self.pathway:
            raise RuntimeError("Pathway is required for market decisions but no Pathway runtime is configured")
        start = perf_counter()
        return self.pathway.process_market(event, lambda source_event: self._process_market_after_pathway(source_event, start))

    def _process_market_after_pathway(self, event, start: float) -> dict:
        component_start = perf_counter()
        features = self.features.add_market(event)
        self.feature_latency.observe((perf_counter() - component_start) * 1000)
        if features.get("duplicate_event"):
            return {"accepted": False, "duplicate": True, "event_id": event.event_id}
        features["asset"] = event.asset
        component_start = perf_counter()
        probability, model_confidence, version = predict(features, self.runtime)
        baseline_probability = probability
        model_score = (probability - 0.5) * 2.0
        short_score = max(-1.0, min(1.0, features.get("return_5s", 0.0) * 20.0))
        long_score = max(-1.0, min(1.0, features.get("return_1m", 0.0) * 10.0))
        history = self._temporal_scores.setdefault(event.asset, deque(maxlen=8))
        history.append(model_score)
        temporal_score = sum(history) / len(history)
        weights = (self.settings.model_weight + self.settings.short_horizon_weight
                   + self.settings.long_horizon_weight + self.settings.momentum_weight
                   + self.settings.sentiment_weight)
        fused = (self.settings.model_weight * (0.7 * model_score + 0.3 * temporal_score)
                 + self.settings.short_horizon_weight * short_score
                 + self.settings.long_horizon_weight * long_score
                 + self.settings.momentum_weight * max(-1.0, min(1.0, features.get("momentum_1m", 0.0) * 10))
                 + self.settings.sentiment_weight * max(-1.0, min(1.0, features.get("news_sentiment_5m", 0.0)))) / max(weights, 1e-9)
        agreement = 1.0 - min(1.0, abs(short_score - long_score) / 2.0)
        confidence = max(0.0, min(1.0, (0.5 * model_confidence + 0.5 * (0.5 + abs(fused) / 2)) * agreement))
        probability = max(0.0, min(1.0, (fused + 1.0) / 2.0))
        self.inference_latency.observe((perf_counter() - component_start) * 1000)
        component_start = perf_counter()
        risk = self.risk.evaluate(probability, confidence, features)
        volatility = float(features.get("volatility_5m", 0.0) or 0.0)
        regime = ("EXTREME_VOLATILITY" if volatility >= self.settings.extreme_volatility_limit else
                  "HIGH_VOLATILITY" if volatility >= self.settings.high_volatility_limit else
                  "LOW_VOLATILITY" if volatility < 0.002 else "NORMAL")
        previous, age = self._asset_decisions.get(event.asset, ("NEUTRAL", 999999))
        age += 1
        direction = previous if (previous == "LONG" and fused >= self.settings.exit_threshold) or (previous == "SHORT" and fused <= -self.settings.exit_threshold) else "NEUTRAL"
        if direction == "NEUTRAL" and age >= self.settings.decision_cooldown_events:
            direction = "LONG" if fused >= self.settings.buy_threshold else "SHORT" if fused <= self.settings.sell_threshold else "NEUTRAL"
        if regime == "EXTREME_VOLATILITY" or not risk.approved:
            direction = "NEUTRAL"
        self._asset_decisions[event.asset] = (direction, 0 if direction != previous else age)
        self.risk_latency.observe((perf_counter() - component_start) * 1000)
        hypothesis = generate_hypothesis(event.asset, probability, confidence, features, risk.to_dict())
        result = PredictionResult(
            prediction_id=str(uuid4()), timestamp=event.timestamp, asset=event.asset,
            prediction=probability, confidence=confidence, model_version=version,
            feature_state_id=features["feature_state_id"], action=("BUY" if direction == "LONG" else "SELL" if direction == "SHORT" else "HOLD"),
            approved=bool(direction != "NEUTRAL" and risk.approved), position_size=(risk.position_size if direction != "NEUTRAL" else 0.0),
            risk_reasons=list(risk.reasons), hypothesis=hypothesis,
        )
        ledger_row = result.model_dump(mode="json")
        # Delayed-label calibration retains the raw baseline model probability;
        # the displayed prediction remains the fused strategy score.
        ledger_row["prediction"] = baseline_probability
        ledger_row["features"] = {key: float(value) for key, value in features.items()
                                  if isinstance(value, (int, float))}
        ledger_row["features"]["asset"] = event.asset
        self.ledger.add(ledger_row)
        self.predictions.appendleft(result.to_dict())
        breakdown = {"xgboost": model_score, "temporal": temporal_score, "short_horizon": short_score,
                     "long_horizon": long_score, "agreement": agreement, "disagreement": 1.0-agreement,
                     "final_score": fused, "direction": direction, "regime": regime}
        self.price_history.appendleft({"timestamp": event.timestamp.isoformat(), "asset": event.asset, "price": float(event.price)})
        self.signal_history.appendleft({"timestamp": event.timestamp.isoformat(), "asset": event.asset, "score": fused})
        proposal = None
        if result.approved:
            proposal = {"ticker": event.asset, "direction": direction, "score": fused, "confidence": confidence,
                        "regime": regime, "expected_return": fused * max(volatility, 0.001),
                        "risk_score": min(1.0, volatility / max(self.settings.extreme_volatility_limit, 1e-9)),
                        "reasons": ["horizons agree" if agreement >= 0.7 else "horizon disagreement lowers confidence"],
                        "timestamp": event.timestamp.isoformat()}
            self.trade_proposals.appendleft(proposal)
        self.predictions[0].update(signal=breakdown, trade_proposal=proposal)
        if not risk.approved or probability > 0.75 or probability < 0.25:
            self.alerts.appendleft({"prediction_id": result.prediction_id, "asset": event.asset,
                                    "action": risk.action, "approved": risk.approved,
                                    "reasons": list(risk.reasons), "confidence": confidence,
                                    "timestamp": event.timestamp.isoformat()})
        self.market_event_count += 1
        now = monotonic()
        self.last_event_time = now
        self._recent_events.append(now)
        elapsed_ms = (perf_counter() - start) * 1000
        self.latency.observe(elapsed_ms)
        return {**result.to_dict(), "signal": breakdown, "trade_proposal": proposal, "features": features,
                "risk": risk.to_dict(), "latency_ms": elapsed_ms}

    def process_news(self, event) -> dict:
        if not self.pathway:
            raise RuntimeError("Pathway is required for news decisions but no Pathway runtime is configured")
        return self.pathway.process_news(event, self._process_news_after_pathway)

    def _process_news_after_pathway(self, event) -> dict:
        self.features.add_news(event)
        self.news_event_count += 1
        return {"event_id": event.event_id, "asset": event.asset,
                "news_sentiment_5m": self.features.snapshot(event.asset).get("news_sentiment_5m", 0),
                "news_count_5m": self.features.snapshot(event.asset).get("news_count_5m", 0)}

    async def process_ground_truth(self, ground_truth) -> dict:
        pending = self.ledger.get(ground_truth.prediction_id)
        if pending is None or pending.get("asset") != ground_truth.asset:
            return {"matched": False, "prediction_id": ground_truth.prediction_id,
                    "reason": "prediction_not_pending_or_asset_mismatch"}
        prediction = self.ledger.resolve(ground_truth.prediction_id)
        if prediction is None:  # Another label may have resolved it concurrently.
            return {"matched": False, "prediction_id": ground_truth.prediction_id,
                    "reason": "prediction_not_pending_or_already_resolved"}
        values = evaluate_prediction(prediction, ground_truth.actual_value)
        from datetime import datetime, timezone
        values.update(timestamp=datetime.now(timezone.utc).isoformat(),
                      model_version=prediction["model_version"])
        self.ledger.record_outcome(values)
        self.outcomes.appendleft(values)
        self.ground_truth_count += 1
        self.correct_predictions += int(values["direction_correct"])
        drift = self.drift.observe(values["error"])
        gate = self.update_gate.evaluate(values["error"], drift["drift_detected"])
        update_queued = False
        if gate.should_update:
            update_queued = self.updater.submit(prediction["features"], ground_truth.actual_value)
        else:
            self.skipped_updates += 1
        self.risk.record_pnl(values["pnl"], prediction.get("position_size", 0.0))
        return {"matched": True, **values, "drift": drift,
                "update": {"should_update": gate.should_update, "reason": gate.reason,
                           "queued": update_queued}}

    def snapshot(self) -> dict:
        now = monotonic()
        window = [event for event in self._recent_events if now - event <= 10]
        rate_window = min(10.0, max(1.0, now - self.started_at))
        return {
            "status": "running", "uptime_seconds": now - self.started_at,
            "events_per_second": len(window) / rate_window,
            "market_events": self.market_event_count, "news_events": self.news_event_count,
            "ground_truth": self.ground_truth_count,
            "accuracy": self.correct_predictions / self.ground_truth_count if self.ground_truth_count else None,
            "active_assets": self.features.active_assets(),
            "latency": self.latency.snapshot(), "ledger": self.ledger.counts(),
            "component_latency": {"features": self.feature_latency.snapshot(),
                                  "inference": self.inference_latency.snapshot(),
                                  "risk": self.risk_latency.snapshot()},
            "drift": self.drift.snapshot(), "learning": {**self.updater.snapshot(),
                "correct_predictions": self.correct_predictions,
                "incorrect_predictions": self.ground_truth_count - self.correct_predictions,
                "skipped_updates": self.skipped_updates},
            "model": {"version": self.runtime.version, "metrics": self.runtime.metrics},
            "pathway": {"running": bool(self.pathway and self.pathway.started and not self.pathway.error),
                        "error": self.pathway.error if self.pathway else None,
                        "submitted": self.pathway.submitted if self.pathway else 0,
                        "output_updates": self.pathway.output_updates if self.pathway else 0,
                        "market_input_updates": self.pathway.market_input_updates if self.pathway else 0,
                        "news_input_updates": self.pathway.news_input_updates if self.pathway else 0,
                        "python_executable": sys.executable,
                        "module_file": self.pathway.module_file if self.pathway else None,
                        "version": self.pathway.version if self.pathway else None,
                        "schema_available": self.pathway.schema_available if self.pathway else False,
                        "dropped_events": self.dropped_pathway_events},
            "risk": {"exposure": self.risk.exposure, "drawdown": self.risk.drawdown},
        }
