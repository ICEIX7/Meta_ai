import asyncio


class VSCodeProvider:

    async def active_file(self):

        script = """
        tell application "Visual Studio Code"

            activate

        end tell
        """

        process = await asyncio.create_subprocess_exec(
            "osascript",
            "-e",
            script,
            stdout=asyncio.subprocess.PIPE,
        )

        await process.communicate()

        return None


vscode_provider = VSCodeProvider()