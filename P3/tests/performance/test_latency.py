from datetime import datetime, timedelta, timezone

from src.observability.latency import measure_latency


def test_latency_measurement_returns_milliseconds():
    assert measure_latency(10.0, 10.125) == 125.0
    start = datetime.now(timezone.utc)
    assert measure_latency(start, start + timedelta(milliseconds=250)) == 250.0
