"""Device-level enrichment."""

import pathway as pw


def enrich_device(transactions):
    return transactions.with_columns(
        device_fingerprint=pw.coalesce(transactions.device_id, "UNKNOWN"),
        ip_fingerprint=pw.coalesce(transactions.ip_address, "UNKNOWN"),
        device_present=(pw.coalesce(transactions.device_id, "") != ""),
        ip_present=(pw.coalesce(transactions.ip_address, "") != ""),
    )
