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
async def test_executor_execute_after_refactor():

    bus = EventBus()

    executor = Executor(
        FakeDispatcher(),
        context=ExecutionContext(),
        events=bus,
    )

    plan = Plan(
        goal="refactor",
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

    results = await executor.execute(plan)

    assert len(results) == 1

    assert results[0].status == ExecutorStatus.SUCCESS
