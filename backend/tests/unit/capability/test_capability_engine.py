from app.capability.engine import CapabilityEngine
from app.capability.registry import CapabilityRegistry
from app.planner.models import Task
from app.tools.registry import ToolRegistry


class FakeTool:

    def __init__(
        self,
        name: str,
        capability: str,
    ):
        self.name = name
        self.capability = capability


def test_capability_engine_matches_task_capability():
    tools = ToolRegistry()
    tools.register(FakeTool("terminal", "terminal"))

    engine = CapabilityEngine(
        CapabilityRegistry(tools),
    )

    match = engine.match_task(
        Task(
            id=1,
            title="Run",
            description="",
            capability="terminal",
        )
    )

    assert match.matched is True
    assert match.tools == ["terminal"]


def test_capability_engine_reports_missing_capability():
    engine = CapabilityEngine(
        CapabilityRegistry(ToolRegistry()),
    )

    match = engine.match_task(
        Task(
            id=1,
            title="Run",
            description="",
            capability="terminal",
        )
    )

    assert match.matched is False
    assert match.tools == []
