from collections import OrderedDict
from threading import RLock
from time import time


class PredictionLedger:
    """Bounded in-memory ledger; each delayed label can resolve one prediction."""

    def __init__(self, max_entries: int = 10000):
        self.max_entries = max_entries
        self._pending: OrderedDict[str, dict] = OrderedDict()
        self._resolved: OrderedDict[str, dict] = OrderedDict()
        self._lock = RLock()

    def add(self, prediction: dict) -> dict:
        item = dict(prediction)
        item.setdefault("created_at", time())
        prediction_id = item["prediction_id"]
        with self._lock:
            self._pending[prediction_id] = item
            self._pending.move_to_end(prediction_id)
            while len(self._pending) > self.max_entries:
                self._pending.popitem(last=False)
        return item

    def resolve(self, prediction_id: str) -> dict | None:
        with self._lock:
            return self._pending.pop(prediction_id, None)

    def record_outcome(self, outcome: dict) -> None:
        with self._lock:
            self._resolved[outcome["prediction_id"]] = dict(outcome)
            self._resolved.move_to_end(outcome["prediction_id"])
            while len(self._resolved) > self.max_entries:
                self._resolved.popitem(last=False)

    def get(self, prediction_id: str) -> dict | None:
        with self._lock:
            item = self._pending.get(prediction_id) or self._resolved.get(prediction_id)
            return dict(item) if item else None

    def pending(self, limit: int = 100) -> list[dict]:
        with self._lock:
            return [dict(item) for item in list(self._pending.values())[-limit:]]

    def outcomes(self, limit: int = 100) -> list[dict]:
        with self._lock:
            return [dict(item) for item in list(self._resolved.values())[-limit:]]

    def counts(self) -> dict:
        with self._lock:
            return {"pending": len(self._pending), "resolved": len(self._resolved)}
