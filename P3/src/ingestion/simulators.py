"""Simulated transaction streams for development and testing."""

from src.ingestion.transactions import create_transaction_stream


def generate_transactions(input_rate=20, nb_rows=None):
    """Create the built-in deterministic stream with normal and fraud events."""
    return create_transaction_stream(input_rate=input_rate, nb_rows=nb_rows)
