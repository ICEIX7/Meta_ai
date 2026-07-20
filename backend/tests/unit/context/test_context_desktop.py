import pytest
from app.context.scanners.desktop import DesktopScanner


@pytest.mark.asyncio
async def test_desktop_scanner():

    scanner = DesktopScanner()

    state = await scanner.scan()

    print(state)

    assert state is not None
