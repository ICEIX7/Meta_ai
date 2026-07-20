import pytest

from app.tools.terminal.tool import TerminalTool


@pytest.mark.asyncio
async def test_terminal_run_command():
    tool = TerminalTool()

    result = await tool.execute(
        {
            "action": "run",
            "command": "printf hello",
        }
    )

    assert result["returncode"] == 0
    assert result["stdout"] == "hello"
    assert result["stderr"] == ""


@pytest.mark.asyncio
async def test_terminal_rejects_unknown_action():
    tool = TerminalTool()

    with pytest.raises(ValueError):
        await tool.execute(
            {
                "action": "open",
                "command": "printf hello",
            }
        )
