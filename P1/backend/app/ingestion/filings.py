from pydantic import BaseModel, Field


class FilingEvent(BaseModel):
    asset: str
    text: str = Field(min_length=1, max_length=100_000)
    source: str = "filing"
