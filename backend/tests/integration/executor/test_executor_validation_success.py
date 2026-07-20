import pytest

from app.executor.context import ExecutionContext
from app.executor.dispatcher import ExecutorDispatcher
from app.executor.executor import Executor
from app.executor.models import (
    ExecutorResult,
    ExecutorStatus,
)

from app.planner.models import (
    Action,
    Plan,
    Task,
)

from app.tools.metadata import ToolMetadata
from app.tools.registry import ToolRegistry


class FakeDispatcher(ExecutorDispatcher):

    async def dispatch(self, action):
        return ExecutorResult(
            status=ExecutorStatus.SUCCESS,
            output={},
        )


class FakeTool:

    name = "browser.open"

    async def execute(self, **kwargs):
        pass


@pytest.mark.asyncio
async def test_executor_validation_success():

    registry = ToolRegistry()

    registry.register(
        FakeTool(),
        ToolMetadata(
            name="browser.open",
            capability="browser",
            description="Open website",
            input_schema={
                "url": "string",
            },
        ),
    )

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
                title="Open",
                description="",
                capability="browser",
                actions=[
                    Action(
                        type="browser.open",
                        input={
                            "url": "https://google.com",
                        },
                    )
                ],
            )
        ],
    )

    results = await executor.execute(plan)

    assert len(results) == 1
    assert results[0].status == ExecutorStatus.SUCCESS
