"""Live sanctions and blacklist ingestion."""

from pathlib import Path

import pathway as pw

from src.schemas import ScreeningSchema


def create_screening_stream(path="data/streams/screening"):
    """Read an append-only screening feed, falling back to reference state."""
    feed = Path(path)
    if feed.exists():
        if feed.is_file():
            raise ValueError("Streaming screening input must be a directory of CSV batches")
        return pw.io.csv.read(str(feed), schema=ScreeningSchema, mode="streaming")
    reference = Path("data/reference/screening.csv")
    if reference.exists():
        return pw.io.csv.read(str(reference), schema=ScreeningSchema, mode="static")
    raise FileNotFoundError(f"Screening feed not found: {feed}")
