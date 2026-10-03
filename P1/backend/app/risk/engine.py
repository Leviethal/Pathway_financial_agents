from dataclasses import asdict, dataclass

from app.risk.constraints import check_constraints
from app.risk.limits import RiskLimits


@dataclass(frozen=True)
class RiskDecision:
    approved: bool
    action: str
    position_size: float
    reasons: tuple[str, ...]

    def to_dict(self) -> dict:
        return asdict(self)


class RiskEngine:
    def __init__(self, limits: RiskLimits | None = None):
        self.limits = limits or RiskLimits()
        self.exposure = 0.0
        self.peak_equity = 1.0
        self.equity = 1.0

    def evaluate(self, prediction: float, confidence: float, features: dict,
                 restricted_assets: set[str] | None = None) -> RiskDecision:
        action = "BUY" if prediction >= 0.5 else "SELL"
        position = min(self.limits.max_position, max(0.0, (confidence - 0.5) * 2 * self.limits.max_position))
        risk_features = {**features, "position_size": position}
        reasons = []
        if confidence < self.limits.confidence_threshold:
            reasons.append("confidence_below_threshold")
        reasons.extend(check_constraints(risk_features, action, self.limits,
                                         self.exposure + position, self.drawdown,
                                         restricted_assets))
        approved = not reasons
        if approved:
            self.exposure += position
        return RiskDecision(approved, action if approved else "HOLD", position if approved else 0.0,
                            tuple(dict.fromkeys(reasons)))

    @property
    def drawdown(self) -> float:
        return max(0.0, (self.peak_equity - self.equity) / self.peak_equity) if self.peak_equity else 0.0

    def record_pnl(self, pnl: float, exposure_release: float = 0.0) -> None:
        self.equity += float(pnl)
        self.peak_equity = max(self.peak_equity, self.equity)
        self.exposure = max(0.0, self.exposure - abs(float(exposure_release)))
