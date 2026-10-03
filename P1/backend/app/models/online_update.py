import asyncio
import logging
from collections import deque

import numpy as np

from app.models.registry import ModelRegistry
from app.streaming.aggregations import FEATURE_NAMES, feature_vector

logger = logging.getLogger("financial_intelligence.learning")


class AsyncModelUpdater:
    """Bounded background candidate trainer. The live model changes only on promotion."""

    def __init__(self, runtime, registry: ModelRegistry | None = None, queue_size: int = 1000,
                 minimum_labels: int = 40, on_promotion=None):
        self.runtime = runtime
        self.registry = registry or ModelRegistry()
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=queue_size)
        self.samples = deque(maxlen=5000)
        self.minimum_labels = minimum_labels
        self.on_promotion = on_promotion
        self._last_candidate_count = 0
        self.task: asyncio.Task | None = None
        self.stats = {"triggered": 0, "skipped_small_sample": 0, "promoted": 0,
                      "discarded": 0, "failed": 0, "queue_dropped": 0}

    def start(self) -> None:
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self._worker(), name="candidate-model-worker")

    def submit(self, features: dict, actual_value: float) -> bool:
        sample = (feature_vector(features), int(float(actual_value) > 0))
        try:
            self.queue.put_nowait(sample)
        except asyncio.QueueFull:
            self.stats["queue_dropped"] += 1
            return False
        self.stats["triggered"] += 1
        return True

    async def _worker(self) -> None:
        while True:
            sample = await self.queue.get()
            try:
                if sample is None:
                    return
                self.samples.append(sample)
                if (len(self.samples) >= self.minimum_labels
                        and len(self.samples) - self._last_candidate_count >= 25):
                    self._last_candidate_count = len(self.samples)
                    await self._train_validate_promote()
            except Exception:
                self.stats["failed"] += 1
                logger.exception("candidate update failed; production model remains active")
            finally:
                self.queue.task_done()

    async def _train_validate_promote(self) -> None:
        # Keep XGBoost and scikit-learn off API startup and the prediction path.
        from app.models.trainer import train_candidate

        rows = list(self.samples)
        X = np.asarray([row[0] for row in rows], dtype=np.float32)
        y = np.asarray([row[1] for row in rows], dtype=np.int32)
        split = max(1, int(len(y) * 0.8))
        if len(set(y[:split])) < 2 or len(set(y[split:])) < 2:
            self.stats["skipped_small_sample"] += 1
            return
        X_train, y_train, X_val, y_val = X[:split], y[:split], X[split:], y[split:]
        candidate = await asyncio.to_thread(train_candidate, X_train, y_train)
        candidate_prob = candidate.predict_proba(X_val)[:, 1]
        production_prob = await asyncio.to_thread(lambda: np.asarray([self.runtime.predict_proba(row)[1] for row in X_val]))
        candidate_metrics = {"accuracy": float(np.mean((candidate_prob >= 0.5) == y_val)),
                             "brier": float(np.mean((candidate_prob - y_val) ** 2)),
                             "validation_rows": len(y_val)}
        production_metrics = {"accuracy": float(np.mean((production_prob >= 0.5) == y_val)),
                              "brier": float(np.mean((production_prob - y_val) ** 2))}
        if (candidate_metrics["accuracy"] + 0.02 < production_metrics["accuracy"]
                or candidate_metrics["brier"] > production_metrics["brier"] + 0.02):
            self.stats["discarded"] += 1
            return
        metadata = self.registry.register_candidate(candidate, candidate_metrics, FEATURE_NAMES,
                                                    parent_version=self.runtime.version)
        self.registry.promote(metadata["version"])
        self.runtime.promote_in_memory(candidate, metadata["version"], candidate_metrics)
        self.stats["promoted"] += 1
        if self.on_promotion:
            self.on_promotion()

    async def stop(self) -> None:
        if self.task and not self.task.done():
            await self.queue.put(None)
            await self.task

    def snapshot(self) -> dict:
        return {**self.stats, "queued": self.queue.qsize(), "labeled_samples": len(self.samples)}
