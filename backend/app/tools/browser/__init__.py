from app.providers.browser import chrome_provider

from .tool import BrowserTool

browser_tool = BrowserTool(
    chrome_provider,
)
