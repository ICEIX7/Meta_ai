from typing import Any

from pydantic import BaseModel, Field

from app.executor.models import ExecutorResult


class DesktopAutomationStep(BaseModel):
    action: str
    input: dict[str, Any] = Field(default_factory=dict)
    approved: bool = True
    title: str | None = None


class DesktopAutomationResult(BaseModel):
    goal: str
    results: list[ExecutorResult] = Field(default_factory=list)
