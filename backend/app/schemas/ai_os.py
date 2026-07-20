from pydantic import BaseModel
from pydantic import Field


class AIOSCommandRequest(BaseModel):
    command: str
    checkpoint: bool = False
    context: dict = Field(default_factory=dict)
    source: str = "text"
