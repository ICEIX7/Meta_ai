import pytest
import asyncio

from app.context.manager import ContextManager, context_manager
from app.context.models import BrowserState, DesktopState


@pytest.mark.asyncio
async def test_context_manager():
    context = await context_manager.snapshot()

    print(context)

    assert context is not None


@pytest.mark.asyncio
async def test_snapshot_starts_independent_scanners_together(monkeypatch):
    manager = ContextManager()
    desktop_started = asyncio.Event()
    browser_started = asyncio.Event()

    async def desktop_scan():
        desktop_started.set()
        await asyncio.wait_for(browser_started.wait(), timeout=1)
        return DesktopState(focused_app="Editor")

    async def browser_scan():
        browser_started.set()
        await asyncio.wait_for(desktop_started.wait(), timeout=1)
        return BrowserState()

    monkeypatch.setattr(manager.desktop, "scan", desktop_scan)
    monkeypatch.setattr(manager.browser, "scan", browser_scan)
    result = await manager.snapshot()
    assert result.desktop.focused_app == "Editor"
    assert result.browser.pages == []
