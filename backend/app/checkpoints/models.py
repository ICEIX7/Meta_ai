from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.executor.models import ExecutorResult
from app.planner.models import Plan


class CheckpointStatus:
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    NEEDS_ATTENTION = "needs_attention"


class ExecutionCheckpoint(BaseModel):
    id: str
    plan: Plan
    status: str = CheckpointStatus.PENDING
    results: list[ExecutorResult] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )
