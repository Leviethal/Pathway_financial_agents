from pathlib import Path
import logging
from threading import RLock

import joblib

from app.config.settings import get_settings
from app.models.registry import ModelRegistry, project_path
from app.models.trainer import train_initial

logger = logging.getLogger("financial_intelligence.models")


class ModelRuntime:
    """One in-memory production model; prediction never performs disk I/O."""

    def __init__(self, model, version: str, feature_names: list[str], metrics: dict | None = None):
        self._model = model
        self.version = version
        self.feature_names = feature_names
        self.metrics = metrics or {}
        self._lock = RLock()

    def predict_proba(self, vector):
        with self._lock:
            model = self._model
        return model.predict_proba([vector])[0]

    def promote_in_memory(self, model, version: str, metrics: dict | None = None):
        with self._lock:
            self._model = model
            self.version = version
            self.metrics = metrics or {}


def load_runtime(registry: ModelRegistry | None = None) -> ModelRuntime:
    from app.streaming.aggregations import FEATURE_NAMES
    settings = get_settings()
    registry = registry or ModelRegistry()
    version = registry.current_version()
    if version:
        try:
            model_path = registry.model_path(version)
            model = joblib.load(model_path)
            metadata = registry.metadata_for(version)
            return ModelRuntime(model, version, metadata.get("feature_schema", FEATURE_NAMES), metadata.get("metrics"))
        except Exception:
            logger.exception("active model could not be loaded; checking configured fallback")

    configured_path = project_path(settings.model_path)
    if configured_path.exists():
        model = joblib.load(configured_path)
        metrics = {}
        registry.register_initial(model, settings.model_version, metrics, FEATURE_NAMES)
        return ModelRuntime(model, settings.model_version, FEATURE_NAMES, metrics)

    model, metrics = train_initial()
    configured_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, configured_path)
    registry.register_initial(model, settings.model_version, metrics, FEATURE_NAMES)
    return ModelRuntime(model, settings.model_version, FEATURE_NAMES, metrics)
