import pytest

from app.executor.context import ExecutionContext
from app.executor.events import EventBus
from app.executor.executor import Executor
from app.executor.models import ExecutorResult, ExecutorStatus
from app.planner.models import Plan, Task, Action


class FakeDispatcher:

    async def dispatch(self, action):

        return ExecutorResult(
            status=ExecutorStatus.SUCCESS,
            output="ok",
        )


@pytest.mark.asyncio
async def test_executor_events():

    bus = EventBus()

    events = []

    bus.subscribe(lambda event: events.append(event.type))

    executor = Executor(
        FakeDispatcher(),
        context=ExecutionContext(),
        events=bus,
    )

    plan = Plan(
        goal="test",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="Browser",
                description="",
                capability="browser",
                actions=[
                    Action(
                        type="browser.tabs",
                    )
                ],
            )
        ],
    )

    await executor.execute(plan)

    assert events == [
        "task.started",
        "action.started",
        "action.completed",
        "task.completed",
    ]
