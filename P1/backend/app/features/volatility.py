import math
import statistics
from collections.abc import Sequence


def realized_volatility(prices: Sequence[float]) -> float:
    if len(prices) < 3:
        return 0.0
    returns = [math.log(b / a) for a, b in zip(prices, prices[1:]) if a > 0 and b > 0]
    return statistics.pstdev(returns) if len(returns) > 1 else 0.0
