from datetime import UTC, datetime

from pydantic import BaseModel, Field


class MetricSnapshot(BaseModel):
    counters: dict[str, int] = Field(default_factory=dict)
    last_event_at: datetime | None = None


class HealthSnapshot(BaseModel):
    status: str = "ok"
    metrics: MetricSnapshot = Field(default_factory=MetricSnapshot)
    checked_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )
