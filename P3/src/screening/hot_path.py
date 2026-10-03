import pathway as pw


def apply_screening(
    transactions,
    screening
):

    sender_screen=(
        transactions
        .join(
            screening,
            transactions.sender_account_id==screening.account_id,
            how=pw.JoinMode.LEFT
        )
        .select(
            *pw.left,
            sender_screening_status=pw.right.screening_status,
            sender_list_type=pw.right.list_type,
            sender_party_id=pw.right.party_id,
        )
    )

    receiver_screen=(
        sender_screen
        .join(
            screening,
            sender_screen.receiver_account_id==screening.account_id,
            how=pw.JoinMode.LEFT
        )
        .select(
            *pw.left,
            receiver_screening_status=pw.right.screening_status,
            receiver_list_type=pw.right.list_type,
            receiver_party_id=pw.right.party_id,
        )
    )

    receiver_screen=receiver_screen.with_columns(
        sender_screening_hit=(
            pw.this.sender_screening_status=="hit"
        ),

        receiver_screening_hit=(
            pw.this.receiver_screening_status=="hit"
        )
    )

    receiver_screen=receiver_screen.with_columns(
        screening_hit=(
            pw.this.sender_screening_hit
            | pw.this.receiver_screening_hit
        )
    )

    return receiver_screen