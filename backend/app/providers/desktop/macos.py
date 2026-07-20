import asyncio

from app.interfaces.desktop import DesktopProvider


class MacOSDesktopProvider(DesktopProvider):

    async def focused_app(self) -> str:

        script = """
        tell application "System Events"
            name of first application process whose frontmost is true
        end tell
        """

        process = await asyncio.create_subprocess_exec(
            "osascript",
            "-e",
            script,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdout, _ = await process.communicate()

        return stdout.decode().strip()

    async def running_apps(self) -> list[str]:

        script = """
        tell application "System Events"
            get name of every application process
        end tell
        """

        process = await asyncio.create_subprocess_exec(
            "osascript",
            "-e",
            script,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdout, _ = await process.communicate()

        text = stdout.decode().strip()

        if not text:
            return []

        return [app.strip() for app in text.split(",")]


desktop_provider = MacOSDesktopProvider()
