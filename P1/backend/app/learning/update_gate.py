from dataclasses import dataclass
from time import monotonic


@dataclass(frozen=True)
class UpdateDecision:
    should_update: bool
    reason: str
    error: float


class UpdateGate:
    def __init__(self, error_threshold: float = 0.10, forced_interval: float = 3600):
        if error_threshold < 0 or forced_interval <= 0:
            raise ValueError("update thresholds must be nonnegative and interval positive")
        self.error_threshold = error_threshold
        self.forced_interval = forced_interval
        self.last_update = monotonic()

    def evaluate(self, error: float, drift_detected: bool = False, now: float | None = None) -> UpdateDecision:
        error = float(error)
        if error < 0:
            raise ValueError("error cannot be negative")
        now = monotonic() if now is None else now
        if error > self.error_threshold:
            return UpdateDecision(True, "error_threshold", error)
        if drift_detected:
            return UpdateDecision(True, "drift", error)
        if now - self.last_update >= self.forced_interval:
            return UpdateDecision(True, "forced_interval", error)
        return UpdateDecision(False, "within_tolerance", error)

    def mark_updated(self, now: float | None = None) -> None:
        self.last_update = monotonic() if now is None else now
