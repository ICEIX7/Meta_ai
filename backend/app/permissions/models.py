from datetime import datetime, UTC
from typing import Any

from pydantic import BaseModel, Field


class PermissionDecision(BaseModel):
    allowed: bool
    reason: str = ""
    risk: str = "low"


class AuditEvent(BaseModel):
    action_type: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    allowed: bool
    reason: str = ""
    risk: str = "low"
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )
