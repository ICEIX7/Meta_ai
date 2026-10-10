from enum import StrEnum

from pydantic import BaseModel
from pydantic import Field


class MemoryType(StrEnum):
    PROFILE = "profile"
    PREFERENCE = "preference"
    TASK = "task"
    EPISODIC = "episodic"
    TEMPORARY = "temporary"
    CORRECTION = "correction"
    ASR_CORRECTION = "asr_correction"
    COMMAND_ALIAS = "command_alias"
    NOTE = "note"


class MemoryMessage(BaseModel):

    role: str

    content: str


class LongTermMemory(BaseModel):

    id: int

    content: str

    tags: list[str] = Field(default_factory=list)

    metadata: dict = Field(default_factory=dict)

    account_id: str = "local"

    memory_type: str = "note"

    confidence: float = 1.0

    created_at: str | None = None

    last_used_at: str | None = None

    @property
    def topic(self) -> str:
        return str(self.metadata.get("topic") or "general")
