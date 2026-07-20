from pydantic import BaseModel
from pydantic import Field


class Action(BaseModel):

    type: str

    input: dict = Field(default_factory=dict)

    expected_output: str | None = None
