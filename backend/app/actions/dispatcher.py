from app.planner.models import Action
from app.tools.registry import tool_registry


class ActionDispatcher:

    def __init__(
        self,
        tool_registry=tool_registry,
    ):
        self.tool_registry = tool_registry

    async def dispatch(
        self,
        action: Action,
    ):

        tool = self.tool_registry.get(
            action.type,
        )

        if tool is None:
            raise ValueError(f"Unknown tool: {action.type}")

        return await tool.execute(
            action.input,
        )


dispatcher = ActionDispatcher()
