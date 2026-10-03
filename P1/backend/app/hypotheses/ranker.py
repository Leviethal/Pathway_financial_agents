def rank_hypotheses(hypotheses: list[dict]) -> list[dict]:
    return sorted(hypotheses, key=lambda item: (
        bool(item.get("approved")), float(item.get("confidence", 0)),
        abs(float(item.get("prediction", 0.5)) - 0.5)
    ), reverse=True)
