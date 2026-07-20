import pytest

from app.executor.context import ExecutionContext
from app.executor.dispatcher import ExecutorDispatcher
from app.executor.executor import Executor

from app.planner.models import (
    Action,
    Plan,
    Task,
)

from app.tools.registry import ToolRegistry


class FakeDispatcher(ExecutorDispatcher):

    async def dispatch(self, action):
        raise AssertionError("Dispatcher should never be called")


@pytest.mark.asyncio
async def test_executor_unknown_tool():

    registry = ToolRegistry()

    executor = Executor(
        FakeDispatcher(),
        registry=registry,
        context=ExecutionContext(),
    )

    plan = Plan(
        goal="test",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="Unknown",
                description="",
                capability="browser",
                actions=[
                    Action(
                        type="browser.unknown",
                        input={},
                    )
                ],
            )
        ],
    )

    with pytest.raises(KeyError):
        await executor.execute(plan)
