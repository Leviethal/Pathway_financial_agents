"""Transaction velocity features over a five-minute event-time window."""

from datetime import timedelta

import pathway as pw


def calculate_velocity(transactions, duration=timedelta(minutes=5)):
    """Return per-sender count, exchange, inflow/outflow and rate features.

    The window is evaluated at each transaction's event time and excludes the
    current event, preventing the transaction from inflating its own history.
    """
    previous = pw.temporal.intervals_over(
        at=transactions.event_time,
        lower_bound=-duration,
        upper_bound=-timedelta(milliseconds=1),
    )

    outgoing = pw.temporal.windowby(
        transactions,
        transactions.event_time,
        window=previous,
        instance=transactions.sender_account_id,
    ).reduce(
        account_id=pw.this._pw_instance,
        event_time=pw.this._pw_window_location,
        transaction_count=pw.reducers.count(),
        outflow=pw.reducers.sum(pw.coalesce(pw.this.amount, 0.0)),
    )

    incoming = pw.temporal.windowby(
        transactions,
        transactions.event_time,
        window=previous,
        instance=transactions.receiver_account_id,
    ).reduce(
        account_id=pw.this._pw_instance,
        event_time=pw.this._pw_window_location,
        inflow=pw.reducers.sum(pw.coalesce(pw.this.amount, 0.0)),
    )

    rate_per_minute: float = duration.total_seconds() / 60.0

    return outgoing.join(
        incoming,
        outgoing.account_id == incoming.account_id,
        outgoing.event_time == incoming.event_time,
        how=pw.JoinMode.LEFT,
    ).select(
        *pw.left,
        inflow=pw.coalesce(pw.right.inflow, pw.cast(float, 0)),
        total_exchange_amount=(
            pw.coalesce(pw.left.outflow, pw.cast(float, 0))
            + pw.coalesce(pw.right.inflow, pw.cast(float, 0))
        ),
        velocity=pw.cast(float, pw.left.transaction_count) / rate_per_minute,
    )
