import pytest

from app.multi_agent.models import AgentRole
from app.multi_agent.models import AgentTask
from app.multi_agent.orchestrator import MultiAgentOrchestrator


class FakeAgent:
    def __init__(self, output="ok"):
        self.output = output
        self.calls = []

    async def run(self, user: str):
        self.calls.append(user)
        return self.output


@pytest.mark.asyncio
async def test_multi_agent_routes_task_by_capability():
    orchestrator = MultiAgentOrchestrator()
    browser_agent = FakeAgent("browser done")
    desktop_agent = FakeAgent("desktop done")

    orchestrator.register(
        AgentRole(
            name="browser",
            capabilities=["browser"],
        ),
        browser_agent,
    )
    orchestrator.register(
        AgentRole(
            name="desktop",
            capabilities=["desktop"],
        ),
        desktop_agent,
    )

    result = await orchestrator.run(
        "open website",
        [
            AgentTask(
                title="inspect tabs",
                prompt="list tabs",
                capability="browser",
            )
        ],
    )

    assert result.ok is True
    assert result.results[0].agent == "browser"
    assert result.results[0].output == "browser done"
    assert browser_agent.calls == ["list tabs"]
    assert desktop_agent.calls == []


def test_multi_agent_raises_for_unknown_assigned_agent():
    orchestrator = MultiAgentOrchestrator()

    with pytest.raises(ValueError):
        orchestrator.select(
            AgentTask(
                title="task",
                prompt="do work",
                assigned_agent="missing",
            )
        )
