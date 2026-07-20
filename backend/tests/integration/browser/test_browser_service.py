import pytest

from app.providers.browser import chrome_provider


@pytest.mark.asyncio
async def test_browser_provider():

    pages = await chrome_provider.tabs()

    print(pages)

    assert pages is not None
    assert isinstance(pages, list)
