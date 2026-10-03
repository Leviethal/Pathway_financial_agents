from datetime import timedelta
import pathway as pw


def prepare_graph_input(transactions):
    return transactions.with_columns(
        graph_sender=pw.coalesce(
            transactions.sender_account_id,
            "UNKNOWN"
        ),
        graph_receiver=pw.coalesce(
            transactions.receiver_account_id,
            "UNKNOWN"
        ),
        graph_device=pw.coalesce(
            transactions.device_id,
            "UNKNOWN"
        )
    )


def create_graph_state(transactions):
    fanout=(
        transactions
        .windowby(
            transactions.event_time,
            window=pw.temporal.sliding(
                hop=timedelta(seconds=30),
                duration=timedelta(minutes=5)
            ),
            instance=transactions.graph_sender
        )
        .reduce(
            account_id=pw.this._pw_instance,
            window_start=pw.this._pw_window_start,
            window_end=pw.this._pw_window_end,
            fanout=pw.reducers.count_distinct(
                pw.this.graph_receiver
            ),
            device_count=pw.reducers.count_distinct(
                pw.this.graph_device
            )
        )
    )

    fanin=(
        transactions
        .windowby(
            transactions.event_time,
            window=pw.temporal.sliding(
                hop=timedelta(seconds=30),
                duration=timedelta(minutes=5)
            ),
            instance=transactions.graph_receiver
        )
        .reduce(
            account_id=pw.this._pw_instance,
            window_start=pw.this._pw_window_start,
            window_end=pw.this._pw_window_end,
            fanin=pw.reducers.count_distinct(
                pw.this.graph_sender
            )
        )
    )

    return fanout,fanin


def create_point_in_time_graph_features(transactions):
    window=pw.temporal.intervals_over(
        at=transactions.event_time,
        lower_bound=-timedelta(minutes=5),
        upper_bound=timedelta(milliseconds=-1)
    )

    fanout=(
        pw.temporal.windowby(
            transactions,
            transactions.event_time,
            window=window,
            instance=transactions.graph_sender
        )
        .reduce(
            account_id=pw.this._pw_instance,
            event_time=pw.this._pw_window_location,
            fanout=pw.reducers.count_distinct(
                pw.this.graph_receiver
            ),
            shared_devices=pw.reducers.count_distinct(
                pw.this.graph_device
            )
        )
    )

    fanin=(
        pw.temporal.windowby(
            transactions,
            transactions.event_time,
            window=window,
            instance=transactions.graph_receiver
        )
        .reduce(
            account_id=pw.this._pw_instance,
            event_time=pw.this._pw_window_location,
            fanin=pw.reducers.count_distinct(
                pw.this.graph_sender
            )
        )
    )

    return fanout,fanin