from src.decision.risk_fusion import fuse_risk
from src.models.fraud_model import predict_calibrated, predict_raw


def test_fused_risk_is_bounded():
    score = fuse_risk.__wrapped__(1.0, 1.0, 1.0, 1.0)

    assert score == 1.0


def test_fraud_model_returns_raw_and_calibrated_probabilities():
    values = (75000, 12, 250000, 75000, 9, 4, 8, 10, 2, 1, 0)
    raw = predict_raw.__wrapped__(*values)
    calibrated = predict_calibrated.__wrapped__(*values)

    assert 0.0 <= raw <= 1.0
    assert 0.0 <= calibrated <= 1.0
