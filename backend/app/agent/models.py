from pydantic import BaseModel

from app.executor.models import ExecutorResult
from app.planner.models import Plan


class AgentResult(BaseModel):
    results: list[ExecutorResult]


class AgentReflection(BaseModel):
    success: bool
    should_retry: bool = False
    failures: list[str] = []
    summary: str = ""


class AgentRun(BaseModel):
    plan: Plan
    results: list[ExecutorResult]
    reflection: AgentReflection
