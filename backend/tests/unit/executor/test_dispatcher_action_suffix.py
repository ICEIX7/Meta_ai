import pytest

from app.executor.dispatcher import ExecutorDispatcher
from app.executor.models import ExecutorStatus
from app.planner.models import Action
from app.tools.registry import ToolRegistry


class EchoTool:
    name = "browser"

    async def execute(
        self,
        arguments: dict,
    ):
        return arguments


class CodingEchoTool(EchoTool):
    name = "coding"


@pytest.mark.asyncio
async def test_dispatcher_injects_action_suffix():
    registry = ToolRegistry()
    registry.register(EchoTool())

    dispatcher = ExecutorDispatcher()
    dispatcher.tool_registry = registry

    result = await dispatcher.dispatch(
        Action(
            type="browser.tabs",
            input={
                "limit": 3,
            },
        )
    )

    assert result.status == ExecutorStatus.SUCCESS
    assert result.output == "{'limit': 3, 'action': 'tabs'}"


@pytest.mark.asyncio
async def test_dispatcher_keeps_explicit_action():
    registry = ToolRegistry()
    registry.register(EchoTool())

    dispatcher = ExecutorDispatcher()
    dispatcher.tool_registry = registry

    result = await dispatcher.dispatch(
        Action(
            type="browser.tabs",
            input={
                "action": "active_tab",
            },
        )
    )

    assert result.status == ExecutorStatus.SUCCESS
    assert result.output == "{'action': 'active_tab'}"


@pytest.mark.asyncio
async def test_dispatcher_maps_bare_coding_action_to_coding_tool():
    registry = ToolRegistry()
    registry.register(CodingEchoTool())

    dispatcher = ExecutorDispatcher()
    dispatcher.tool_registry = registry

    result = await dispatcher.dispatch(Action(type="write", input={"path": "README.md"}))

    assert result.status == ExecutorStatus.SUCCESS
    assert result.output == "{'path': 'README.md', 'action': 'write'}"
