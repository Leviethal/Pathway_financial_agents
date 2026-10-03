from collections.abc import Sequence


def price_at_or_before(points: Sequence[tuple[float, float]], timestamp: float, lookback: float) -> float:
    target = timestamp - lookback
    for ts, price in reversed(points):
        if ts <= target:
            return price
    return points[0][1] if points else 0.0


def simple_return(current: float, previous: float) -> float:
    return current / previous - 1.0 if previous > 0 else 0.0
