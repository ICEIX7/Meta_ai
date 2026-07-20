from typing import Any

from pydantic import BaseModel, Field


class Capability(BaseModel):
    name: str
    description: str
    parameters: dict[str, Any] = Field(default_factory=dict)
