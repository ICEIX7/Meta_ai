import pytest

from app.interfaces.browser import BrowserProvider
from app.tools.browser.tool import BrowserTool


class FakeBrowserProvider(BrowserProvider):

    async def tabs(self):
        return ["facebook", "github"]

    async def active_tab(self):
        return "facebook"


@pytest.mark.asyncio
async def test_browser_tabs():

    tool = BrowserTool(
        FakeBrowserProvider(),
    )

    result = await tool.execute(
        {
            "action": "tabs",
        }
    )

    assert result == ["facebook", "github"]


@pytest.mark.asyncio
async def test_browser_active_tab():

    tool = BrowserTool(
        FakeBrowserProvider(),
    )

    result = await tool.execute(
        {
            "action": "active_tab",
        }
    )

    assert result == "facebook"
