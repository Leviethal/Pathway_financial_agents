import asyncio
from datetime import datetime, timezone

from app.ingestion.market import MarketEvent
from app.learning.outcome import GroundTruth
from app.streaming.pipeline import PipelineService


class FakeRuntime:
    version = "test-v1"
    metrics = {}

    def predict_proba(self, features):
        return [0.05, 0.95]

    def promote_in_memory(self, *_args, **_kwargs):
        raise AssertionError("update worker must not run in the hot path")


def test_pipeline_duplicate_prediction_ledger_delayed_label_and_skip():
    async def exercise():
        service = PipelineService(FakeRuntime())
        event = MarketEvent(event_id="e1", timestamp=datetime.now(timezone.utc),
                            asset="AAPL", price=100, volume=20)
        prediction = service.process_market(event)
        assert prediction["prediction_id"]
        assert prediction["feature_state_id"]
        assert service.process_market(event)["duplicate"]
        outcome = await service.process_ground_truth(GroundTruth(
            prediction_id=prediction["prediction_id"], asset="AAPL", actual_value=0.01
        ))
        assert outcome["matched"]
        assert not outcome["update"]["should_update"]
        assert service.ledger.counts()["pending"] == 0
    asyncio.run(exercise())


def test_mismatched_asset_does_not_consume_pending_prediction():
    async def exercise():
        service = PipelineService(FakeRuntime())
        event = MarketEvent(event_id="e2", timestamp=datetime.now(timezone.utc),
                            asset="AAPL", price=100, volume=20)
        prediction = service.process_market(event)
        result = await service.process_ground_truth(GroundTruth(
            prediction_id=prediction["prediction_id"], asset="MSFT", actual_value=0.01
        ))
        assert not result["matched"]
        assert service.ledger.counts()["pending"] == 1
    asyncio.run(exercise())
