from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


class MarketEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    asset: str
    price: float = Field(gt=0, allow_inf_nan=False)
    volume: float = Field(ge=0, allow_inf_nan=False)
    source: str = "simulator"

    @field_validator("asset")
    @classmethod
    def normalize_asset(cls, value: str) -> str:
        value = value.strip().upper()
        if not value:
            raise ValueError("asset cannot be empty")
        return value
