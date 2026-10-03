import statistics
from collections.abc import Sequence


def anomaly_score(value: float, history: Sequence[float]) -> float:
    if len(history) < 5:
        return 0.0
    deviation = statistics.pstdev(history)
    if deviation <= 1e-12:
        return 0.0
    z = abs(value - statistics.mean(history)) / deviation
    return min(1.0, z / 6.0)
