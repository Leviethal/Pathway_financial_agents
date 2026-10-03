from app.models.inference import predict
from app.streaming.aggregations import FEATURE_NAMES


class FakeRuntime:
    version = "test-v1"

    def predict_proba(self, features):
        assert len(features) == len(FEATURE_NAMES)
        return [0.2, 0.8]


def test_fast_inference_returns_probability_confidence_and_version():
    probability, confidence, version = predict({"return_1m": 0.01}, FakeRuntime())
    assert probability == 0.8
    assert confidence == 0.8
    assert version == "test-v1"
