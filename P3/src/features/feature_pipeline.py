"""Unified streaming feature pipeline."""

from src.enrichment.device import enrich_device
from src.enrichment.geo import enrich_geo
from src.features.graph import prepare_graph_input
from src.features.windows import prepare_feature_input


def build_features(transactions):
    """Add transaction-level geography, device, window and graph fields."""
    enriched = enrich_geo(enrich_device(transactions))
    return prepare_graph_input(prepare_feature_input(enriched))
