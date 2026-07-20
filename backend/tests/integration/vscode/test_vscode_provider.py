import pytest

from app.providers.vscode.macos import vscode_provider


@pytest.mark.asyncio
async def test_vscode_provider():

    result = await vscode_provider.active_file()

    print(result)

    assert True
