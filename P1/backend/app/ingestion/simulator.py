import math
import random
from datetime import datetime, timedelta, timezone
from typing import Iterator

from app.ingestion.market import MarketEvent
from app.ingestion.news import NewsEvent


class MarketSimulator:
    """Seeded multi-asset stream with regimes that exercise the update gate."""

    def __init__(self, assets=None, seed=42, start=None):
        self.assets = assets or ["AAPL", "MSFT", "NVDA", "SPY"]
        self.rng = random.Random(seed)
        self.start = start or datetime.now(timezone.utc)
        self.index = 0
        self.prices = {asset: 100 + 40 * i for i, asset in enumerate(self.assets)}

    def next_event(self) -> MarketEvent:
        asset = self.assets[self.index % len(self.assets)]
        regime = (self.index // max(1, len(self.assets))) % 30
        drift = 0.001 if regime < 10 else (-0.002 if regime < 20 else 0.0002)
        shock = self.rng.gauss(0, 0.006 if regime != 20 else 0.035)
        previous = self.prices[asset]
        price = max(0.01, previous * (1 + drift + shock))
        self.prices[asset] = price
        event = MarketEvent(
            timestamp=self.start + timedelta(milliseconds=self.index * 250),
            asset=asset, price=price,
            volume=max(1.0, self.rng.lognormvariate(6, 0.6) * (4 if regime == 20 else 1)),
        )
        self.index += 1
        return event

    def events(self, count: int) -> Iterator[MarketEvent]:
        for _ in range(count):
            yield self.next_event()

    def news_event(self, index: int | None = None) -> NewsEvent:
        index = self.index if index is None else index
        asset = self.assets[index % len(self.assets)]
        regime = (index // max(1, len(self.assets))) % 3
        sentiment = (0.75, -0.7, 0.1)[regime] + self.rng.uniform(-0.1, 0.1)
        return NewsEvent(asset=asset, sentiment=max(-1, min(1, sentiment)),
                         importance=self.rng.uniform(0.4, 1), source="simulator",
                         text=f"Synthetic {asset} event with sentiment {sentiment:.2f}")

    def company_event(self, index: int | None = None) -> NewsEvent:
        """Create a lightweight company event carried by the shared Pathway news connector."""
        index = self.index if index is None else index
        asset = self.assets[index % len(self.assets)]
        event_type = ("earnings", "filing", "guidance")[index % 3]
        severity = self.rng.uniform(0.55, 1.0)
        sentiment = self.rng.choice((-1.0, 1.0)) * severity
        return NewsEvent(asset=asset, sentiment=sentiment, importance=severity,
                         source="simulated_company_event",
                         text=f"Simulated {event_type} event with severity {severity:.2f}")


def delayed_outcome(prediction, rng: random.Random | None = None) -> float:
    """Return future simple return; includes correct, small-error and bad cases."""
    rng = rng or random.Random()
    bucket = rng.random()
    predicted = float(prediction)
    if bucket < 0.55:
        return max(-0.2, min(0.2, predicted + rng.uniform(-0.04, 0.04)))
    if bucket < 0.85:
        return max(-0.2, min(0.2, predicted + rng.choice((-1, 1)) * rng.uniform(0.11, 0.2)))
    return -predicted + rng.uniform(-0.04, 0.04)
