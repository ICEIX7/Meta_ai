import asyncio
import pytest

from app.executor.context import ExecutionContext
from app.executor.executor import Executor
from app.planner.models import Plan, Task, Action


class CancelDispatcher:

    def __init__(self):
        self.cancelled = False

    async def dispatch(self, action):

        if action.type == "fail":

            raise RuntimeError("boom")

        try:

            await asyncio.sleep(5)

        except asyncio.CancelledError:

            self.cancelled = True

            raise


@pytest.mark.asyncio
async def test_cancel_parallel():

    dispatcher = CancelDispatcher()

    executor = Executor(
        dispatcher,
        context=ExecutionContext(),
    )

    plan = Plan(
        goal="cancel",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="Fail",
                description="",
                capability="browser",
                actions=[
                    Action(type="fail"),
                ],
            ),
            Task(
                id=2,
                title="Slow",
                description="",
                capability="browser",
                actions=[
                    Action(type="slow"),
                ],
            ),
        ],
    )

    with pytest.raises(RuntimeError):

        await executor.execute(plan)

    assert dispatcher.cancelled is True
