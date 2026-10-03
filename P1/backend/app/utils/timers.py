from collections import deque
from threading import Lock
from time import perf_counter


class LatencyTracker:
    def __init__(self, max_samples: int = 10000):
        self.samples = deque(maxlen=max_samples)
        self._lock = Lock()

    def observe(self, milliseconds: float) -> None:
        with self._lock:
            self.samples.append(max(0.0, float(milliseconds)))

    def snapshot(self) -> dict:
        import numpy as np
        with self._lock:
            values = np.asarray(self.samples, dtype=float)
        if not len(values):
            return {"count": 0, "p50_ms": 0.0, "p95_ms": 0.0, "p99_ms": 0.0}
        return {"count": int(len(values)), "p50_ms": float(np.percentile(values, 50)),
                "p95_ms": float(np.percentile(values, 95)), "p99_ms": float(np.percentile(values, 99))}


def timed(tracker: LatencyTracker):
    class Timer:
        def __enter__(self):
            self.start = perf_counter()
            return self
        def __exit__(self, *_):
            tracker.observe((perf_counter() - self.start) * 1000)
    return Timer()
