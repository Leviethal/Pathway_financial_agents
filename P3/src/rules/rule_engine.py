"""Real-time deterministic rule engine."""


def evaluate_rules(features):
    from src.rules.rules import prohibited_pattern_rules, velocity_rules

    features = features or {}
    prohibited = prohibited_pattern_rules(features)
    velocity = velocity_rules(features)
    risk = max(prohibited["risk"], velocity["risk"])
    reasons = prohibited["reasons"] + velocity["reasons"]
    return {"risk": risk, "reasons": reasons, "reason": "|".join(reasons)}
