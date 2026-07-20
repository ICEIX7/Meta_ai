from typing import Any

from pydantic import BaseModel, Field


class AgentResponse(BaseModel):
    success: bool
    message: str
    data: dict[str, Any] = Field(default_factory=dict)
