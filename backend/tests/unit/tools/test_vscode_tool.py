import pytest

from app.tools.vscode.tool import VSCodeTool


class FakeVSCodeProvider:

    async def active_file(self):
        return "/workspace/app.py"


@pytest.mark.asyncio
async def test_vscode_tool_reads_active_file():
    tool = VSCodeTool(FakeVSCodeProvider())

    result = await tool.execute(
        {
            "action": "active_file",
        }
    )

    assert result == "/workspace/app.py"


@pytest.mark.asyncio
async def test_vscode_tool_rejects_unknown_action():
    tool = VSCodeTool(FakeVSCodeProvider())

    with pytest.raises(ValueError):
        await tool.execute(
            {
                "action": "workspace",
            }
        )
