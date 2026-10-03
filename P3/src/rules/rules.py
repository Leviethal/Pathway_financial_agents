"""Deterministic fraud rules."""


def velocity_rules(features):
    features = features or {}
    count = int(features.get("transaction_count", 0) or 0)
    amount = float(features.get("total_amount", 0) or 0)
    reasons = []
    if count >= int(features.get("velocity_count_limit", 10)):
        reasons.append("HIGH_VELOCITY")
    if amount >= float(features.get("velocity_amount_limit", 100000)):
        reasons.append("HIGH_WINDOW_AMOUNT")
    return {"risk": min(1.0, 0.2 * len(reasons)), "reasons": reasons}


def prohibited_pattern_rules(features):
    features = features or {}
    reasons = []
    if features.get("screening_hit"):
        reasons.append("SCREENING_HIT")
    if features.get("sanctioned_country"):
        reasons.append("PROHIBITED_COUNTRY")
    if features.get("prohibited_pattern"):
        reasons.append("PROHIBITED_PATTERN")
    return {"risk": 1.0 if reasons else 0.0, "reasons": reasons}
