from enum import Enum

from pydantic import BaseModel
from pydantic import Field


class Action(BaseModel):
    type: str

    input: dict = Field(default_factory=dict)

    output: str | None = None

    retry: int = 0

    timeout: int | None = None

    expected_output: str | None = None


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class Task(BaseModel):

    id: int

    title: str

    description: str

    capability: str

    depends_on: list[int] = Field(default_factory=list)

    priority: int = 1

    status: TaskStatus = TaskStatus.PENDING

    actions: list[Action] = Field(default_factory=list)


class Plan(BaseModel):

    goal: str

    reasoning: str

    tasks: list[Task] = Field(default_factory=list)
