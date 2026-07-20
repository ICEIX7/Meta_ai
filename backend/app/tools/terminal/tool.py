import asyncio

from app.tools.base import Tool


class TerminalTool(Tool):

    name = "terminal"

    capability = "terminal"

    description = "Run shell commands"

    schema = {
        "required": [
            "command",
        ],
    }

    async def execute(
        self,
        arguments: dict,
    ):

        action = arguments.get("action", "run")

        if action != "run":
            raise ValueError(f"Unknown terminal action: {action}")

        command = arguments.get("command")

        if not command:
            raise ValueError("Missing required argument: command")

        cwd = arguments.get("cwd")

        timeout = arguments.get("timeout", 30)

        process = await asyncio.create_subprocess_shell(
            command,
            cwd=cwd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout,
            )
        except TimeoutError:
            process.kill()
            await process.wait()
            raise TimeoutError(f"Command timed out after {timeout} seconds")

        return {
            "returncode": process.returncode,
            "stdout": stdout.decode(),
            "stderr": stderr.decode(),
        }
