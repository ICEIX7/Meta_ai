import httpx
from playwright.async_api import async_playwright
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

    async def _with_page(self, operation):
        async with async_playwright() as playwright:
            browser = await playwright.chromium.connect_over_cdp(self.host)
            pages = [page for context in browser.contexts for page in context.pages]
            if not pages:
                raise RuntimeError("No controllable browser page is open")
            page = pages[-1]
            try:
                return await operation(page)
            finally:
                await browser.close()

    async def inspect(self):
        async def operation(page):
            return {
                "url": page.url,
                "title": await page.title(),
                "text": (await page.locator("body").inner_text())[:20_000],
            }
        return await self._with_page(operation)

    async def click(self, selector: str):
        async def operation(page):
            await page.locator(selector).first.click(timeout=10_000)
            return {"clicked": True, "selector": selector, "url": page.url}
        return await self._with_page(operation)

    async def type_text(self, selector: str, text: str, submit: bool = False):
        async def operation(page):
            target = page.locator(selector).first
            await target.fill(text, timeout=10_000)
            if submit:
                await target.press("Enter")
            return {"typed": True, "selector": selector, "submitted": submit, "url": page.url}
        return await self._with_page(operation)

    async def verify(self, selector: str | None = None, text: str | None = None):
        async def operation(page):
            locator = page.locator(selector).first if selector else page.locator("body")
            visible = await locator.is_visible(timeout=5_000)
            content = await locator.inner_text(timeout=5_000) if visible else ""
            matched = visible and (not text or text.lower() in content.lower())
            return {"verified": matched, "visible": visible, "selector": selector, "text": text, "url": page.url}
        return await self._with_page(operation)


chrome_provider = ChromeProvider()
