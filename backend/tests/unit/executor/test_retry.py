import pytest

from app.executor.context import ExecutionContext
from app.executor.executor import Executor
from app.executor.models import ExecutorResult, ExecutorStatus
from app.planner.models import Action, Plan, Task


class RetryDispatcher:

    def __init__(self):
        self.calls = 0

    async def dispatch(self, action):

        self.calls += 1

        if self.calls < 3:
            raise RuntimeError("temporary error")

        return ExecutorResult(
            status=ExecutorStatus.SUCCESS,
            output="ok",
        )


@pytest.mark.asyncio
async def test_retry_success():

    dispatcher = RetryDispatcher()

    executor = Executor(
        dispatcher,
        context=ExecutionContext(),
    )

    plan = Plan(
        goal="retry",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="Retry",
                description="",
                capability="browser",
                actions=[
                    Action(
                        type="browser.tabs",
                        retry=2,
                    )
                ],
            )
        ],
    )

    results = await executor.execute(plan)

    assert dispatcher.calls == 3
    assert len(results) == 1
