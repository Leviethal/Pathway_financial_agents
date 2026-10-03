from collections.abc import Sequence


def sentiment_summary(events: Sequence[tuple[float, float, float]], timestamp: float, seconds: float) -> tuple[float, int]:
    relevant = [(sentiment, importance) for ts, sentiment, importance in events if timestamp - seconds <= ts <= timestamp]
    if not relevant:
        return 0.0, 0
    total_weight = sum(weight for _, weight in relevant)
    mean = sum(value * weight for value, weight in relevant) / total_weight if total_weight else 0.0
    return mean, len(relevant)
