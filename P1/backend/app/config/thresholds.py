from .settings import get_settings

settings = get_settings()
CONFIDENCE_THRESHOLD = settings.confidence_threshold
UPDATE_THRESHOLD = settings.update_threshold
DRIFT_THRESHOLD = settings.drift_threshold
