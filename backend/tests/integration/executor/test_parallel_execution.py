import asyncio
import time
import pytest

from app.executor.context import ExecutionContext
from app.executor.executor import Executor
from app.executor.models import ExecutorResult, ExecutorStatus
from app.planner.models import Plan, Task, Action


class SlowDispatcher:

    async def dispatch(self, action):

        await asyncio.sleep(1)

        return ExecutorResult(
            status=ExecutorStatus.SUCCESS,
            output="ok",
        )


@pytest.mark.asyncio
async def test_parallel_execution():

    executor = Executor(
        SlowDispatcher(),
        context=ExecutionContext(),
    )

    plan = Plan(
        goal="parallel",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="A",
                description="",
                capability="browser",
                actions=[Action(type="a")],
            ),
            Task(
                id=2,
                title="B",
                description="",
                capability="browser",
                actions=[Action(type="b")],
            ),
        ],
    )

    start = time.perf_counter()

    await executor.execute(plan)

    elapsed = time.perf_counter() - start

    assert elapsed < 1.5
