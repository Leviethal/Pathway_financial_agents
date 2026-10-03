"""Latency measurement for the sub-second path."""


def measure_latency(start_time, end_time):
    """Return elapsed latency in milliseconds for numeric or datetime inputs."""
    elapsed = end_time - start_time
    if hasattr(elapsed, "total_seconds"):
        return max(0.0, elapsed.total_seconds() * 1000.0)
    return max(0.0, float(elapsed) * 1000.0)
