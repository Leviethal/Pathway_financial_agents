from datetime import datetime, timedelta, timezone

from app.ingestion.market import MarketEvent
from app.ingestion.news import NewsEvent
from app.streaming.windows import FeatureEngine


def event(asset, price, second, event_id=None):
    return MarketEvent(event_id=event_id or f"{asset}-{second}",
                       timestamp=datetime(2025, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=second),
                       asset=asset, price=price, volume=10)


def test_multiple_asset_window_features_and_news():
    engine = FeatureEngine()
    engine.add_market(event("AAPL", 100, 0))
    features = engine.add_market(event("AAPL", 101, 5))
    engine.add_market(event("MSFT", 200, 5))
    engine.add_news(NewsEvent(asset="AAPL", sentiment=0.8, importance=1,
                              timestamp=datetime(2025, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=5)))
    features = engine.snapshot("AAPL")
    assert features["price_5s"] == 100
    assert features["return_5s"] > 0
    assert features["volume_30s"] == 20
    assert features["news_sentiment_5m"] == 0.8
    assert engine.snapshot("MSFT")["price"] == 200


def test_duplicate_and_out_of_order_events_are_safe():
    engine = FeatureEngine()
    engine.add_market(event("AAPL", 100, 0))
    duplicate = engine.add_market(event("AAPL", 300, 0, event_id="AAPL-0"))
    engine.add_market(event("AAPL", 110, 10))
    late = engine.add_market(event("AAPL", 105, 5))
    assert duplicate["duplicate_event"] is True
    assert late["price"] == 110
    assert engine.duplicate_count == 1
