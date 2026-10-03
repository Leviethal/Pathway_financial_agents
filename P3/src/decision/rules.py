import pathway as pw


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

    if amount>=50000:
        risk+=0.30
        reasons.append("HIGH_AMOUNT")

    if transaction_count>=10:
        risk+=0.20
        reasons.append("HIGH_VELOCITY")

    if unique_receivers>=8:
        risk+=0.15
        reasons.append("HIGH_FANOUT")

    if fanout>=8:
        risk+=0.15
        reasons.append("GRAPH_FANOUT")

    if fanin>=8:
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