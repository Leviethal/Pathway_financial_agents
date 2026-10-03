from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, Field


class NewsEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    asset: str
    sentiment: float = Field(ge=-1, le=1)
    importance: float = Field(default=0.5, ge=0, le=1)
    source: str = "manual"
    text: str | None = None
