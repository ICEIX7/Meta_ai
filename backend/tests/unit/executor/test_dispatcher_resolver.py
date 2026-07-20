import pytest

from app.planner.models import Action
from app.executor.context import ExecutionContext
from app.executor.dispatcher import ExecutorDispatcher
from app.executor.models import ExecutorStatus
from app.executor.resolver import VariableResolver
from app.tools.registry import ToolRegistry


class FakeTool:

    name = "browser"

    async def execute(self, arguments):

        return arguments


@pytest.mark.asyncio
async def test_dispatcher_resolves_variables():

    context = ExecutionContext()

    context.set(
        "browser.tabs",
        ["google.com"],
    )

    registry = ToolRegistry()

    registry.register(
        FakeTool(),
    )

    dispatcher = ExecutorDispatcher()

    dispatcher.tool_registry = registry

    dispatcher.resolver = VariableResolver(
        context,
    )

    result = await dispatcher.dispatch(
        Action(
            type="browser.tabs",
            input={
                "tabs": "${browser.tabs}",
            },
        )
    )

    assert result.status == ExecutorStatus.SUCCESS

    assert "google.com" in result.output
