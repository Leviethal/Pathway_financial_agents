from datetime import timedelta
import pathway as pw


@pw.udf(return_type=float)
def _normalize_amount(amount: float | None) -> float:
    return float(amount or 0.0)


def prepare_feature_input(transactions):
    return transactions.with_columns(
        feature_amount=_normalize_amount(transactions.amount),
        feature_receiver=pw.coalesce(
            transactions.receiver_account_id,
            "UNKNOWN"
        ),
        feature_device=pw.coalesce(
            transactions.device_id,
            "UNKNOWN"
        ),
        feature_ip=pw.coalesce(
            transactions.ip_address,
            "UNKNOWN"
        )
    )


def create_account_window_state(transactions):
    return (
        transactions
        .windowby(
            transactions.event_time,
            window=pw.temporal.sliding(
                hop=timedelta(seconds=30),
                duration=timedelta(minutes=5)
            ),
            instance=transactions.sender_account_id,
            behavior=pw.temporal.common_behavior(
                cutoff=timedelta(minutes=10)
            )
        )
        .reduce(
            account_id=pw.this._pw_instance,
            window_start=pw.this._pw_window_start,
            window_end=pw.this._pw_window_end,
            transaction_count=pw.reducers.count(),
            total_amount=pw.reducers.sum(
                _normalize_amount(pw.this.feature_amount)
            ),
            max_amount=pw.reducers.max(
                _normalize_amount(pw.this.feature_amount)
            ),
            unique_receivers=pw.reducers.count_distinct(
                pw.this.feature_receiver
            ),
            unique_devices=pw.reducers.count_distinct(
                pw.this.feature_device
            ),
            unique_ips=pw.reducers.count_distinct(
                pw.this.feature_ip
            )
        )
    )


def create_point_in_time_features(transactions):
    window=pw.temporal.intervals_over(
        at=transactions.event_time,
        lower_bound=-timedelta(minutes=5),
        upper_bound=-timedelta(milliseconds=1)
    )

    return (
        pw.temporal.windowby(
            transactions,
            transactions.event_time,
            window=window,
            instance=transactions.sender_account_id
        )
        .reduce(
            account_id=pw.this._pw_instance,
            event_time=pw.this._pw_window_location,
            transaction_count=pw.reducers.count(),
            total_amount=pw.reducers.sum(
                _normalize_amount(pw.this.feature_amount)
            ),
            max_amount=pw.reducers.max(
                _normalize_amount(pw.this.feature_amount)
            ),
            unique_receivers=pw.reducers.count_distinct(
                pw.this.feature_receiver
            ),
            unique_devices=pw.reducers.count_distinct(
                pw.this.feature_device
            ),
            unique_ips=pw.reducers.count_distinct(
                pw.this.feature_ip
            )
        )
    )