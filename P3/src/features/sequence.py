"""Transaction sequence indicators, computed from caller-supplied history."""

from collections import Counter


def calculate_sequence_features(transactions):
    """Summarize rapid repetition and burst behavior in an ordered sequence.

    Each item must contain ``event_time`` and may contain ``amount`` and
    ``receiver_account_id``. Returns a compact feature dictionary.
    """
    rows = sorted(transactions, key=lambda row: row.get("event_time"))
    amounts = [float(row.get("amount") or 0.0) for row in rows]
    receivers = [row.get("receiver_account_id") for row in rows]
    repeats = sum(count - 1 for count in Counter(receivers).values() if count > 1)
    intervals = []
    for previous, current in zip(rows, rows[1:]):
        delta = (current["event_time"] - previous["event_time"]).total_seconds()
        intervals.append(max(0.0, delta))
    return {
        "sequence_count": len(rows),
        "repeated_receiver_count": repeats,
        "rapid_sequence_count": sum(delta <= 60 for delta in intervals),
        "amount_acceleration": amounts[-1] - amounts[0] if len(amounts) > 1 else 0.0,
    }
