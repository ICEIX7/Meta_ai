from app.interfaces.browser import BrowserProvider

from app.tools.base import Tool


class BrowserTool(Tool):

    name = "browser"

    capability = "browser"

    description = "Interact with browser"

    def __init__(
        self,
        provider: BrowserProvider,
    ):
        self.provider = provider

    async def execute(
        self,
        arguments: dict,
    ):

        action = arguments.get("action")

        if action == "tabs":

            return await self.provider.tabs()

        if action == "active_tab":

            return await self.provider.active_tab()

        raise ValueError(f"Unknown browser action: {action}")
