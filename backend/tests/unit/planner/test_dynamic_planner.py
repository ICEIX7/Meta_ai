from app.capability.engine import CapabilityEngine
from app.capability.registry import CapabilityRegistry
from app.planner.dynamic import DynamicPlanner
from app.planner.models import Plan, Task
from app.tools.registry import ToolRegistry


class FakeTool:

    def __init__(
        self,
        name: str,
        capability: str,
    ):
        self.name = name
        self.capability = capability


def test_dynamic_planner_marks_ready_plan():
    registry = ToolRegistry()
    registry.register(FakeTool("terminal", "terminal"))

    planner = DynamicPlanner(
        capabilities=CapabilityEngine(
            CapabilityRegistry(registry),
        )
    )

    analysis = planner.analyze(
        Plan(
            goal="run",
            reasoning="",
            tasks=[
                Task(
                    id=1,
                    title="Run",
                    description="",
                    capability="terminal",
                )
            ],
        )
    )

    assert analysis.ready is True
    assert analysis.executable_tasks == [
        1,
    ]
    assert analysis.blocked_tasks == []


def test_dynamic_planner_reports_missing_capabilities_and_filters_tasks():
    registry = ToolRegistry()
    registry.register(FakeTool("browser", "browser"))

    planner = DynamicPlanner(
        capabilities=CapabilityEngine(
            CapabilityRegistry(registry),
        )
    )

    plan = Plan(
        goal="mixed",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="Tabs",
                description="",
                capability="browser",
            ),
            Task(
                id=2,
                title="Run",
                description="",
                capability="terminal",
                depends_on=[
                    1,
                ],
            ),
        ],
    )

    analysis = planner.analyze(plan)
    executable = planner.executable_only(plan)

    assert analysis.ready is False
    assert analysis.missing_capabilities == [
        "terminal",
    ]
    assert analysis.executable_tasks == [
        1,
    ]
    assert analysis.blocked_tasks == [
        2,
    ]
    assert [task.id for task in executable.tasks] == [
        1,
    ]
