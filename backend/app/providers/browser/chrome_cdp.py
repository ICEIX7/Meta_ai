import httpx
from app.interfaces.browser import BrowserProvider


class ChromeProvider(BrowserProvider):
    def __init__(self):

        self.host = "http://127.0.0.1:9222"

    async def tabs(self):

        try:

            async with httpx.AsyncClient() as client:

                response = await client.get(f"{self.host}/json")

                return response.json()

        except httpx.ConnectError:

            return []

    async def active_tab(self):

        tabs = await self.tabs()

        for tab in tabs:

            if tab.get("type") != "page":
                continue

            return tab

        return None


chrome_provider = ChromeProvider()
