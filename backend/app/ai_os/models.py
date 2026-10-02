from typing import Any

from pydantic import BaseModel, Field

from app.executor.models import ExecutorResult


class AIOSRequest(BaseModel):
    command: str
    checkpoint: bool = False
    context: dict[str, Any] = Field(default_factory=dict)
    source: str = "text"


class AIOSResult(BaseModel):
    command: str
    ok: bool = True
    response: Any = None
    results: list[ExecutorResult] = Field(default_factory=list)
    error: str | None = None
    checkpoint_id: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)
    intent: dict[str, Any] | None = None
    actions: list[dict[str, Any]] = Field(default_factory=list)
    learning: dict[str, Any] | None = None
    verification: dict[str, Any] | None = None
    intelligence: dict[str, Any] | None = None
