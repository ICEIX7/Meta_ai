import pytest

from app.tools.desktop import open_app as open_app_module
from app.tools.desktop.open_app import OpenAppTool


@pytest.mark.asyncio
async def test_open_app(monkeypatch):

    calls = []

    def fake_run(command, check=False):
        calls.append(
            {
                "command": command,
                "check": check,
            }
        )

    tool = OpenAppTool()

    monkeypatch.setattr(open_app_module.subprocess, "run", fake_run)

    result = await tool.execute(
        {
            "app": "Calculator",
        }
    )

    assert result == "Calculator opened"
    assert calls == [
        {
            "command": [
                "open",
                "-a",
                "Calculator",
            ],
            "check": True,
        }
    ]
