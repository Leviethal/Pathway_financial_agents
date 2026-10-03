from collections import deque
import statistics


class ErrorDriftDetector:
    def __init__(self, threshold: float = 0.20, window: int = 100):
        self.threshold = threshold
        self.errors = deque(maxlen=max(2, window))

    def observe(self, error: float) -> dict:
        self.errors.append(max(0.0, float(error)))
        score = statistics.mean(self.errors) if self.errors else 0.0
        return {"drift_score": score, "drift_detected": len(self.errors) >= 5 and score > self.threshold}

    def snapshot(self) -> dict:
        score = statistics.mean(self.errors) if self.errors else 0.0
        return {"drift_score": score, "drift_detected": len(self.errors) >= 5 and score > self.threshold,
                "observations": len(self.errors)}
