import asyncio

from app.context.context import AIContext

from app.context.scanners.desktop import DesktopScanner
from app.context.scanners.browser import BrowserScanner
from app.context.models import (
    VSCodeState,
    TerminalState,
)


class ContextManager:

    def __init__(self):

        self.desktop = DesktopScanner()

        self.browser = BrowserScanner()

    async def snapshot(
        self,
    ) -> AIContext:

        desktop, browser = await asyncio.gather(
            self.desktop.scan(), self.browser.scan(),
        )

        return AIContext(
            desktop=desktop,
            browser=browser,
            vscode=VSCodeState(),
            terminal=TerminalState(),
            memory=[],
        )


context_manager = ContextManager()
