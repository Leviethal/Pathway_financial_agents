"""Customer/account profile enrichment."""

import pathway as pw


def enrich_profile(transactions, profiles):
    return transactions.join(
        profiles,
        transactions.sender_account_id == profiles.account_id,
        how=pw.JoinMode.LEFT,
    ).select(
        *pw.left,
        customer_id=pw.right.customer_id,
        customer_name=pw.right.customer_name,
        customer_country=pw.right.country,
        customer_risk_level=pw.right.risk_level,
    )
