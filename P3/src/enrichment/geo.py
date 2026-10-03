"""Geographical enrichment."""

import pathway as pw


def enrich_geo(transactions):
    result = transactions.with_columns(
        cross_border=(transactions.sender_country != transactions.receiver_country),
        sender_country_normalized=pw.str.lower(pw.coalesce(transactions.sender_country, "")),
        receiver_country_normalized=pw.str.lower(pw.coalesce(transactions.receiver_country, "")),
    )
    return result
