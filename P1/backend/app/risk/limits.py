from dataclasses import dataclass


@dataclass(frozen=True)
class RiskLimits:
    confidence_threshold: float = 0.55
    max_position: float = 10000.0
    max_exposure: float = 50000.0
    max_volatility: float = 0.08
    max_drawdown: float = 0.20
