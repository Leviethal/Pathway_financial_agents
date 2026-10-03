def check_constraints(features: dict, action: str, limits, exposure: float = 0.0,
                      drawdown: float = 0.0, restricted_assets: set[str] | None = None) -> list[str]:
    reasons = []
    if action not in {"BUY", "SELL", "HOLD"}:
        reasons.append("invalid_action")
    if abs(float(features.get("position_size", 0))) > limits.max_position:
        reasons.append("position_limit")
    if abs(exposure) > limits.max_exposure:
        reasons.append("exposure_limit")
    if float(features.get("volatility_1m", 0)) > limits.max_volatility:
        reasons.append("volatility_limit")
    if drawdown > limits.max_drawdown:
        reasons.append("drawdown_limit")
    if restricted_assets and features.get("asset") in restricted_assets:
        reasons.append("compliance_restricted_asset")
    return reasons
