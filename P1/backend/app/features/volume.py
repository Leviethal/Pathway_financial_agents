from collections.abc import Sequence


def volume_in_window(points: Sequence[tuple[float, float]], timestamp: float, seconds: float) -> float:
    cutoff = timestamp - seconds
    return sum(volume for ts, volume in points if cutoff <= ts <= timestamp)
