from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


ApprovalStatus = Literal["pending", "approved", "rejected"]


class ApprovalItem(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    title: str
    description: str
    actions: list[dict[str, Any]] = Field(default_factory=list)
    source: str = "unknown"
    status: ApprovalStatus = "pending"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    results: list[dict[str, Any]] = Field(default_factory=list)
    workspace: str = ""
    editor_snapshot_id: str = ""


class ApprovalCreateRequest(BaseModel):
    title: str
    description: str
    actions: list[dict[str, Any]] = Field(default_factory=list)
    source: str = "unknown"


class ApprovalDecisionRequest(BaseModel):
    approved: bool
