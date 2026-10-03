from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from collections import OrderedDict

from app.config.settings import get_settings
from app.features.anomaly import anomaly_score
from app.features.price import price_at_or_before, simple_return
from app.features.sentiment import sentiment_summary
from app.features.volatility import realized_volatility
from app.features.volume import volume_in_window


def epoch(value: datetime) -> float:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.timestamp()


@dataclass
class AssetWindow:
    retention_seconds: float = 900.0
    max_points: int = 5000
    prices: deque = field(default_factory=deque)  # (epoch, price, volume, event id)
    news: deque = field(default_factory=deque)  # (epoch, sentiment, importance)

    def _expire(self, timestamp: float) -> None:
        cutoff = timestamp - self.retention_seconds
        while self.prices and self.prices[0][0] < cutoff:
            self.prices.popleft()
        while len(self.prices) > self.max_points:
            self.prices.popleft()
        while self.news and self.news[0][0] < cutoff:
            self.news.popleft()
        while len(self.news) > 1000:
            self.news.popleft()

    def add_market(self, event) -> dict:
        ts = epoch(event.timestamp)
        row = (ts, float(event.price), float(event.volume), event.event_id)
        if self.prices and ts < self.prices[-1][0]:
            items = list(self.prices)
            index = next((i for i, item in enumerate(items) if item[0] > ts), len(items))
            items.insert(index, row)
            self.prices = deque(items)
        else:
            self.prices.append(row)
        self._expire(max(ts, self.prices[-1][0]))
        # A late event updates history, while the returned state remains the
        # latest state already observed for the asset.
        return self.snapshot()

    def add_news(self, event) -> None:
        ts = epoch(event.timestamp)
        item = (ts, float(event.sentiment), float(event.importance))
        items = list(self.news)
        index = next((i for i, old in enumerate(items) if old[0] > ts), len(items))
        items.insert(index, item)
        self.news = deque(items)
        self._expire(max(ts, self.prices[-1][0] if self.prices else ts))

    def snapshot(self, timestamp: float | None = None) -> dict:
        if not self.prices:
            return {}
        ts = self.prices[-1][0] if timestamp is None else timestamp
        price_points = [(row[0], row[1]) for row in self.prices if row[0] <= ts]
        if not price_points:
            price_points = [(self.prices[-1][0], self.prices[-1][1])]
        prices = [p for _, p in price_points]
        current = price_points[-1][1]
        at = lambda seconds: price_at_or_before(price_points, ts, seconds)
        r5s = simple_return(current, at(5))
        r30s = simple_return(current, at(30))
        r1m = simple_return(current, at(60))
        r5m = simple_return(current, at(300))
        recent_returns = [simple_return(b, a) for a, b in zip(prices[-61:], prices[-60:])]
        baseline = [simple_return(b, a) for a, b in zip(prices[-301:-1], prices[-300:])]
        sentiment, news_count = sentiment_summary(list(self.news), ts, 300)
        volume_points = [(row[0], row[2]) for row in self.prices if row[0] <= ts]
        recent_return = simple_return(prices[-1], prices[-2]) if len(prices) > 1 else 0.0
        return {
            "price": current, "price_5s": at(5), "price_30s": at(30), "price_5m": at(300),
            "volume_30s": volume_in_window(volume_points, ts, 30),
            "volume_5m": volume_in_window(volume_points, ts, 300),
            "return_5s": r5s, "return_1m": r1m, "return_5m": r5m,
            "volatility_1m": realized_volatility(prices[-61:]),
            "volatility_5m": realized_volatility(prices[-301:]),
            "momentum_1m": r1m, "momentum_5m": r5m,
            "news_sentiment_5m": sentiment, "news_count_5m": news_count,
            "anomaly_score": anomaly_score(recent_return, baseline),
            "feature_state_id": f"{round(ts * 1000)}:{len(price_points)}",
        }


class FeatureEngine:
    def __init__(self, retention_seconds: int | None = None):
        settings = get_settings()
        self.retention_seconds = retention_seconds or max(settings.window_5m * 3, 900)
        self.assets: OrderedDict[str, AssetWindow] = OrderedDict()
        self.seen: OrderedDict[str, None] = OrderedDict()
        self.max_assets = 5000
        self.duplicate_count = 0

    def _state(self, asset: str) -> AssetWindow:
        if asset not in self.assets:
            self.assets[asset] = AssetWindow(retention_seconds=self.retention_seconds)
            if len(self.assets) > self.max_assets:
                self.assets.popitem(last=False)
        else:
            self.assets.move_to_end(asset)
        return self.assets[asset]

    def add_market(self, event) -> dict:
        state = self._state(event.asset)
        if event.event_id in self.seen:
            self.duplicate_count += 1
            return {**state.snapshot(), "duplicate_event": True}
        self.seen[event.event_id] = None
        if len(self.seen) > 100000:
            self.seen.popitem(last=False)
        return state.add_market(event)

    def add_news(self, event) -> None:
        if event.asset:
            self._state(event.asset).add_news(event)

    def snapshot(self, asset: str) -> dict:
        state = self.assets.get(asset)
        return state.snapshot() if state else {}

    def active_assets(self) -> list[str]:
        return list(self.assets)
