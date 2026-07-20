import asyncio

from app.models.browser import BrowserPage


class MacBrowserProvider:

    async def current_page(
        self,
    ) -> BrowserPage | None:

        script = """
        tell application "Google Chrome"

            if not (exists front window) then
                return ""
            end if

            set currentTab to active tab of front window
            set pageTitle to title of currentTab
            set pageUrl to URL of currentTab

            return pageTitle & "||" & pageUrl

        end tell
        """

        process = await asyncio.create_subprocess_exec(
            "osascript",
            "-e",
            script,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdout, stderr = await process.communicate()

        if process.returncode != 0:
            print("AppleScript Error:")
            print(stderr.decode())
            return None

        result = stdout.decode().strip()

        print("AppleScript Output:", repr(result))

        if not result:
            return None

        parts = result.split("||", 1)

        if len(parts) != 2:
            print("Invalid AppleScript Output:", result)
            return None

        title, url = parts

        return BrowserPage(
            title=title,
            url=url,
            browser="Google Chrome",
        )

mac_browser_provider = MacBrowserProvider()
