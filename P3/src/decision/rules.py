from pathlib import Path

import pathway as pw
import yaml

with (Path(__file__).parents[2] / "config" / "thresholds.yaml").open(encoding="utf-8") as _stream:
    _THRESHOLDS = yaml.safe_load(_stream)
_RULE_LIMITS = _THRESHOLDS["velocity"]
_RULE_LIMITS.update(_THRESHOLDS.get("rules", {}))


def _evaluate_rules(
    amount,
    transaction_count,
    unique_receivers,
    fanout,
    fanin,
    cross_border,
    screening_hit
):

    amount=float(amount or 0.0)
    transaction_count=int(transaction_count or 0)
    unique_receivers=int(unique_receivers or 0)
    fanout=int(fanout or 0)
    fanin=int(fanin or 0)
    cross_border=bool(cross_border)
    screening_hit=bool(screening_hit)

    risk=0.0
    reasons=[]

    if screening_hit:
        return 1.0,"SCREENING_HIT"

    if amount>=_RULE_LIMITS.get("high_amount", 50000):
        risk+=0.30
        reasons.append("HIGH_AMOUNT")

    if transaction_count>=_RULE_LIMITS.get("transactions_5min", 10):
        risk+=0.20
        reasons.append("HIGH_VELOCITY")

    if unique_receivers>=_RULE_LIMITS.get("unique_receivers", 8):
        risk+=0.15
        reasons.append("HIGH_FANOUT")

    if fanout>=_RULE_LIMITS.get("fanout", 8):
        risk+=0.15
        reasons.append("GRAPH_FANOUT")

    if fanin>=_RULE_LIMITS.get("fanin", 8):
        risk+=0.15
        reasons.append("GRAPH_FANIN")

    if cross_border:
        risk+=0.10
        reasons.append("CROSS_BORDER")

    return min(risk,1.0),"|".join(reasons)


@pw.udf(return_type=float)
def rule_risk(
    amount,
    transaction_count,
    unique_receivers,
    fanout,
    fanin,
    cross_border,
    screening_hit
):
    risk, _ = _evaluate_rules(
        amount,
        transaction_count,
        unique_receivers,
        fanout,
        fanin,
        cross_border,
        screening_hit
    )
    return risk


@pw.udf(return_type=str)
def rule_reason(
    amount,
    transaction_count,
    unique_receivers,
    fanout,
    fanin,
    cross_border,
    screening_hit
):
    _, reason = _evaluate_rules(
        amount,
        transaction_count,
        unique_receivers,
        fanout,
        fanin,
        cross_border,
        screening_hit
    )
    return reason
