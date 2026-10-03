from datetime import datetime, timezone

import numpy as np
from pydantic import BaseModel, Field

from app.streaming.aggregations import feature_vector


class PredictionResult(BaseModel):
    prediction_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    asset: str
    prediction: float = Field(ge=0, le=1)
    confidence: float = Field(ge=0, le=1)
    model_version: str
    feature_state_id: str
    action: str = "HOLD"
    approved: bool = False
    position_size: float = 0.0
    risk_reasons: list[str] = Field(default_factory=list)
    hypothesis: dict = Field(default_factory=dict)

    def to_dict(self) -> dict:
        return self.model_dump(mode="json")


def predict(features: dict, runtime) -> tuple[float, float, str]:
    vector = feature_vector(features)
    probabilities = runtime.predict_proba(vector)
    probability = float(np.clip(probabilities[1], 0, 1))
    return probability, max(probability, 1 - probability), runtime.version
