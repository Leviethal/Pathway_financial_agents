from collections import OrderedDict, deque
from threading import RLock


class KnowledgeState:
    def __init__(self, max_per_asset: int = 200, max_assets: int = 1000):
        self.max_per_asset = max_per_asset
        self.max_assets = max_assets
        self._events = OrderedDict()
        self._lock = RLock()

    def add(self, asset: str, event: dict) -> None:
        with self._lock:
            key = asset.upper()
            self._events.setdefault(key, deque(maxlen=self.max_per_asset)).append(dict(event))
            self._events.move_to_end(key)
            while len(self._events) > self.max_assets:
                self._events.popitem(last=False)

    def recent(self, asset: str | None = None, limit: int = 100) -> list[dict]:
        with self._lock:
            if asset:
                return list(self._events.get(asset.upper(), []))[-limit:]
            return [item for rows in self._events.values() for item in list(rows)[-limit:]][-limit:]

    def snapshot(self) -> dict:
        with self._lock:
            return {asset: len(events) for asset, events in self._events.items()}
