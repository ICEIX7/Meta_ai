from app.tools.base import Tool


class VSCodeTool(Tool):

    name = "vscode"

    capability = "vscode"

    description = "Inspect Visual Studio Code state"

    schema = {
        "required": [
            "action",
        ],
    }

    def __init__(
        self,
        provider,
    ):
        self.provider = provider

    async def execute(
        self,
        arguments: dict,
    ):

        action = arguments.get("action")

        if action == "active_file":
            return await self.provider.active_file()

        raise ValueError(f"Unknown vscode action: {action}")
