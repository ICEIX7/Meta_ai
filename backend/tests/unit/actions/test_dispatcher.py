import pytest

from app.planner.models import Action
from app.actions.dispatcher import dispatcher
from app.tools.registry import ToolRegistry


class FakeTool:

    name = "fake"

    async def execute(
        self,
        arguments: dict,
    ):
        return "OK"


@pytest.mark.asyncio
async def test_dispatch():

    registry = ToolRegistry()

    registry.register(
        FakeTool(),
    )

    old_registry = dispatcher.tool_registry

    dispatcher.tool_registry = registry

    try:

        action = Action(
            type="fake",
            input={},
        )

        result = await dispatcher.dispatch(
            action,
        )

        assert result == "OK"

    finally:

        dispatcher.tool_registry = old_registry


@pytest.mark.asyncio
async def test_unknown_tool():

    registry = ToolRegistry()

    old_registry = dispatcher.tool_registry

    dispatcher.tool_registry = registry

    try:

        action = Action(
            type="unknown",
            input={},
        )

        with pytest.raises(ValueError):

            await dispatcher.dispatch(
                action,
            )

    finally:

        dispatcher.tool_registry = old_registry
