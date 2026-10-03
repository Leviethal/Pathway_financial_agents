"""Small dependency-free metrics registry suitable for embedding/export."""

from collections import defaultdict
from threading import Lock

_METRICS = defaultdict(list)
_LOCK = Lock()


def record_metric(name, value):
    with _LOCK:
        _METRICS[str(name)].append(float(value))
    return value


def get_metrics():
    with _LOCK:
        return {name: tuple(values) for name, values in _METRICS.items()}
