import subprocess

from app.tools.base import Tool


class OpenAppTool(Tool):

    name = "desktop.open_app"

    capability = "desktop"

    description = "Open application on macOS"

    async def execute(
        self,
        arguments: dict,
    ):

        app = arguments["app"]

        subprocess.run(
            [
                "open",
                "-a",
                app,
            ],
            check=True,
        )

        return f"{app} opened"
