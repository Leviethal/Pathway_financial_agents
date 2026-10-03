from pathlib import Path

import pathway as pw
import yaml


with (Path(__file__).parents[2]/"config"/"thresholds.yaml").open() as stream:
    DECISION_THRESHOLDS=yaml.safe_load(stream)["decision"]


def _make_decision(
    screening_hit,
    risk_score,
    rule_reason
):

    if screening_hit:
        return "DECLINE","SANCTIONS_OR_BLACKLIST_HIT"

    risk_score=float(risk_score or 0)

    if risk_score>=DECISION_THRESHOLDS.get("lock", 1.01):
        return "LOCK",rule_reason or "CRITICAL_RISK"

    if risk_score>=DECISION_THRESHOLDS["decline"]:
        return "DECLINE",rule_reason or "VERY_HIGH_RISK"

    if risk_score>=DECISION_THRESHOLDS["review"]:
        return "HOLD",rule_reason or "HIGH_RISK"

    if risk_score>=DECISION_THRESHOLDS.get("flag", 0.30):
        return "FLAG",rule_reason or "MEDIUM_RISK"

    return "ALLOW","LOW_RISK"


@pw.udf(return_type=str)
def decision_action(screening_hit, risk_score, rule_reason):
    return _make_decision(screening_hit, risk_score, rule_reason)[0]


@pw.udf(return_type=str)
def decision_reason(screening_hit, risk_score, rule_reason):
    return _make_decision(screening_hit, risk_score, rule_reason)[1]


make_decision=_make_decision
