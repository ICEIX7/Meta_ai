from typing import Any, Protocol

from pydantic import BaseModel, Field


class RunnableAgent(Protocol):
    async def run(
        self,
        user: str,
    ) -> Any:
        ...


class AgentRole(BaseModel):
    name: str
    description: str = ""
    capabilities: list[str] = Field(default_factory=list)


class AgentTask(BaseModel):
    title: str
    prompt: str
    capability: str | None = None
    assigned_agent: str | None = None


class RoutedAgentResult(BaseModel):
    agent: str
    task: str
    output: Any = None
    error: str | None = None


class MultiAgentResult(BaseModel):
    goal: str
    results: list[RoutedAgentResult] = Field(default_factory=list)
    verification: RoutedAgentResult | None = None

    @property
    def ok(
        self,
    ) -> bool:
        verified = self.verification is None or self.verification.error is None
        return verified and all(result.error is None for result in self.results)
