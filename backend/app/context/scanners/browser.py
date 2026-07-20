from app.context.models import BrowserState
from app.models.browser import BrowserPage

from app.providers.browser import chrome_provider

from app.events.bus import event_bus
from app.events.event import create_event
from app.events.types import EventType


class BrowserScanner:

    async def scan(
        self,
    ) -> BrowserState:

        tabs = await chrome_provider.tabs()

        pages: list[BrowserPage] = []

        for tab in tabs:

            if tab.get("type") != "page":
                continue

            pages.append(
                BrowserPage(
                    title=tab.get("title", ""),
                    url=tab.get("url", ""),
                    browser="Google Chrome",
                )
            )

        return BrowserState(
            pages=pages,
        )

    async def publish(
        self,
    ):

        browser = await self.scan()

        await event_bus.publish(
            create_event(
                EventType.BROWSER_CHANGED,
                {
                    "browser": browser,
                },
            )
        )
