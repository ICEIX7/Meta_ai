from app.capability.engine import CapabilityEngine
from app.capability.registry import CapabilityRegistry
from app.planner.dynamic import DynamicPlanner
from app.planner.models import Plan, Task
from app.planner.reasoner import PlannerReasoner
from app.tools.registry import ToolRegistry


class FakeTool:

    name = "browser"
    capability = "browser"


def test_planner_reasoner_reports_readiness():
    registry = ToolRegistry()
    registry.register(FakeTool())

    reasoner = PlannerReasoner(
        DynamicPlanner(
            capabilities=CapabilityEngine(
                CapabilityRegistry(registry),
            )
        )
    )

    assert reasoner.ready(
        Plan(
            goal="test",
            reasoning="",
            tasks=[
                Task(
                    id=1,
                    title="Tabs",
                    description="",
                    capability="browser",
                )
            ],
        )
    ) is True
