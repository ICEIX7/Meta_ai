import pytest

from app.executor.context import ExecutionContext
from app.executor.executor import Executor
from app.executor.models import ExecutorResult, ExecutorStatus
from app.planner.models import Action, Plan, Task


class FakeDispatcher:

    def __init__(self):
        self.order = []

    async def dispatch(self, action):
        self.order.append(action.type)

        return ExecutorResult(
            status=ExecutorStatus.SUCCESS,
            output="ok",
        )


@pytest.mark.asyncio
async def test_scheduler_execution():

    dispatcher = FakeDispatcher()

    executor = Executor(
        dispatcher,
        context=ExecutionContext(),
    )

    plan = Plan(
        goal="test",
        reasoning="",
        tasks=[
            Task(
                id=2,
                title="Summary",
                description="",
                capability="llm",
                depends_on=[1],
                actions=[
                    Action(type="llm.summary"),
                ],
            ),
            Task(
                id=1,
                title="Tabs",
                description="",
                capability="browser",
                actions=[
                    Action(type="browser.tabs"),
                ],
            ),
        ],
    )

    await executor.execute(plan)

    assert dispatcher.order == [
        "browser.tabs",
        "llm.summary",
    ]
