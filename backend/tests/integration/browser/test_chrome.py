import pytest

from app.providers.browser.chrome_cdp import chrome_provider


@pytest.mark.asyncio
async def test_chrome_provider():

    tabs = await chrome_provider.tabs()

    print(tabs)

    assert tabs is not None