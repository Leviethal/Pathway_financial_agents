from datetime import datetime, timezone

from pydantic import BaseModel, Field


class GroundTruth(BaseModel):
    prediction_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    asset: str
    actual_value: float = Field(allow_inf_nan=False)


class Outcome(BaseModel):
    prediction_id: str
    asset: str
    prediction: float
    actual_value: float
    error: float
    pnl: float
    calibration_error: float
    direction_correct: bool
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
