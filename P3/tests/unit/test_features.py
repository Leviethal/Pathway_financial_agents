from datetime import datetime, timedelta, timezone

from src.features.sequence import calculate_sequence_features


def test_sequence_features_detect_rapid_repeats_and_amount_acceleration():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    rows = [
        {"event_time": start, "amount": 10, "receiver_account_id": "A"},
        {"event_time": start + timedelta(seconds=20), "amount": 25, "receiver_account_id": "A"},
        {"event_time": start + timedelta(seconds=40), "amount": 60, "receiver_account_id": "B"},
    ]
    result = calculate_sequence_features(rows)
    assert result == {
        "sequence_count": 3,
        "repeated_receiver_count": 1,
        "rapid_sequence_count": 2,
        "amount_acceleration": 50.0,
    }
