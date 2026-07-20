from pydantic import BaseModel, Field


class Capability(BaseModel):
    name: str
    tools: list[str] = Field(default_factory=list)


class CapabilityMatch(BaseModel):
    capability: str
    tools: list[str] = Field(default_factory=list)
    matched: bool = False
