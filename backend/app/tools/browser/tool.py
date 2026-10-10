from app.interfaces.browser import BrowserProvider

from app.tools.base import Tool


class BrowserTool(Tool):

    name = "browser"

    capability = "browser"

    description = "Interact with browser"
    schema = {"type": "object", "required": ["action"], "properties": {
        "action": {"enum": ["tabs", "active_tab", "inspect", "click", "type", "verify"]},
        "selector": {"type": "string"}, "text": {"type": "string"}, "submit": {"type": "boolean"},
    }}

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

        if action == "inspect":
            return await self.provider.inspect()

        if action == "click":
            selector = str(arguments.get("selector") or "").strip()
            if not selector:
                raise ValueError("selector is required")
            return await self.provider.click(selector)

        if action == "type":
            selector = str(arguments.get("selector") or "").strip()
            if not selector:
                raise ValueError("selector is required")
            return await self.provider.type_text(
                selector,
                str(arguments.get("text") or ""),
                bool(arguments.get("submit")),
            )

        if action == "verify":
            return await self.provider.verify(arguments.get("selector"), arguments.get("text"))

        raise ValueError(f"Unknown browser action: {action}")
