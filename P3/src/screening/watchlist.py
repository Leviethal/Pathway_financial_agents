"""Thread-safe in-memory watchlist index for low-latency lookups."""

from threading import RLock

_INDEX = {}
_LOCK = RLock()


def update_watchlist(entries=None, *, account_id=None, entry=None):
    """Upsert entries or return a snapshot; entries are keyed by account id."""
    updates = list(entries or [])
    if account_id is not None:
        updates.append({**(entry or {}), "account_id": account_id})
    with _LOCK:
        for item in updates:
            key = str(item["account_id"])
            _INDEX[key] = dict(item)
        return dict(_INDEX)


def lookup_watchlist(account_id):
    with _LOCK:
        value = _INDEX.get(str(account_id))
        return dict(value) if value is not None else None
