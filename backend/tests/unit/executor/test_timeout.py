import asyncio
import pytest

from app.executor.context import ExecutionContext
from app.executor.executor import Executor
from app.planner.models import Plan, Task, Action


class SlowDispatcher:

    async def dispatch(self, action):

        await asyncio.sleep(2)


@pytest.mark.asyncio
async def test_timeout():

    executor = Executor(
        SlowDispatcher(),
        context=ExecutionContext(),
    )

    plan = Plan(
        goal="timeout",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="Slow",
                description="",
                capability="browser",
                actions=[
                    Action(
                        type="browser.tabs",
                        timeout=1,
                    )
                ],
            )
        ],
    )

    with pytest.raises(asyncio.TimeoutError):
        await executor.execute(plan)
