from app.risk.engine import RiskEngine
from app.risk.limits import RiskLimits


def test_confidence_and_volatility_constraints():
    risk = RiskEngine(RiskLimits(confidence_threshold=0.6, max_volatility=0.05))
    assert risk.evaluate(0.9, 0.9, {"asset": "AAPL", "volatility_1m": 0.01}).approved
    low_confidence = risk.evaluate(0.51, 0.51, {"asset": "MSFT", "volatility_1m": 0})
    assert not low_confidence.approved
    assert "confidence_below_threshold" in low_confidence.reasons
    high_volatility = risk.evaluate(0.9, 0.9, {"asset": "NVDA", "volatility_1m": 0.2})
    assert "volatility_limit" in high_volatility.reasons


def test_exposure_drawdown_and_compliance_limits():
    risk = RiskEngine(RiskLimits(max_position=8000, max_exposure=9000, max_drawdown=0.2))
    first = risk.evaluate(0.99, 0.99, {"asset": "AAPL"})
    assert first.approved
    second = risk.evaluate(0.99, 0.99, {"asset": "MSFT"})
    assert "exposure_limit" in second.reasons
    risk.record_pnl(-0.3, first.position_size)
    drawdown = risk.evaluate(0.99, 0.99, {"asset": "AAPL"})
    assert "drawdown_limit" in drawdown.reasons
    restricted = risk.evaluate(0.99, 0.99, {"asset": "BAD"}, {"BAD"})
    assert "compliance_restricted_asset" in restricted.reasons
