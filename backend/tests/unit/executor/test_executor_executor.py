import pytest

from app.executor.dispatcher import ExecutorDispatcher
from app.executor.executor import Executor
from app.executor.models import (
    ExecutorResult,
    ExecutorStatus,
)
from app.planner.models import Action, Plan, Task
from app.tools.metadata import ToolMetadata
from app.tools.registry import ToolRegistry


class FakeDispatcher(ExecutorDispatcher):

    async def dispatch(self, action):
        return ExecutorResult(
            status=ExecutorStatus.SUCCESS,
            output={
                "ok": True,
            },
        )


class FakeTool:

    def __init__(self, name):
        self.name = name


@pytest.mark.asyncio
async def test_executor():

    registry = ToolRegistry()

    registry.register(
        FakeTool("browser.open"),
        ToolMetadata(
            name="browser.open",
            capability="browser",
            description="Open browser",
        ),
    )

    registry.register(
        FakeTool("browser.summary"),
        ToolMetadata(
            name="browser.summary",
            capability="browser",
            description="Summary browser",
        ),
    )

    plan = Plan(
        goal="Test",
        reasoning="Test",
        tasks=[
            Task(
                id=1,
                title="Browser",
                description="Open browser",
                capability="browser",
                actions=[
                    Action(
                        type="browser.open",
                    ),
                    Action(
                        type="browser.summary",
                    ),
                ],
            )
        ],
    )

    executor = Executor(
        dispatcher=FakeDispatcher(),
        registry=registry,
    )

    results = await executor.execute(plan)

    assert len(results) == 2
    assert results[0].status == ExecutorStatus.SUCCESS
    assert results[1].status == ExecutorStatus.SUCCESS


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [
    ExecutorResult(status=ExecutorStatus.FAILED, error="tool unavailable"),
    ExecutorResult(status=ExecutorStatus.SUCCESS, verification={"passed": False}),
    ExecutorResult(status=ExecutorStatus.SUCCESS, output={"ok": False}),
])
async def test_reported_failure_stops_remaining_actions_and_dependents(failure):
    calls = []

    class Dispatcher:
        async def dispatch(self, action):
            calls.append(action.type)
            return failure

    plan = Plan(goal="Goal", reasoning="Test", tasks=[
        Task(id=1, title="Read", description="Read evidence", capability="coding",
             actions=[Action(type="coding.inspect"), Action(type="coding.patch")]),
        Task(id=2, title="Publish", description="Dependent effect", capability="github",
             depends_on=[1], actions=[Action(type="github.push")]),
    ])
    results = await Executor(Dispatcher()).execute(plan)
    assert len(results) == 1
    assert calls == ["coding.inspect"]
    assert plan.tasks[0].status.value == "failed"
    assert plan.tasks[1].status.value == "pending"
