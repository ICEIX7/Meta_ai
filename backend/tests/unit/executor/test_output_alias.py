import pytest

from app.executor.context import ExecutionContext
from app.executor.executor import Executor
from app.executor.models import ExecutorResult, ExecutorStatus
from app.planner.models import Action, Plan, Task


class FakeDispatcher:

    async def dispatch(self, action):

        return ExecutorResult(
            status=ExecutorStatus.SUCCESS,
            output="hello",
        )


@pytest.mark.asyncio
async def test_output_alias():

    context = ExecutionContext()

    executor = Executor(
        FakeDispatcher(),
        context=context,
    )

    plan = Plan(
        goal="test",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="Test",
                description="",
                capability="test",
                actions=[
                    Action(
                        type="browser.tabs",
                        output="tabs",
                    )
                ],
            )
        ],
    )

    await executor.execute(plan)

    assert context.get("tabs") == "hello"



