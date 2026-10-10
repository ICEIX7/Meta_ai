from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ExecutorStatus(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"


class ExecutorResult(BaseModel):

    status: ExecutorStatus

    output: Any = None

    error: str | None = None

    verification: dict[str, Any] = Field(default_factory=dict)
