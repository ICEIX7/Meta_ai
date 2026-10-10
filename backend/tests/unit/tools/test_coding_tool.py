import pytest

from app.tools.coding.tool import CodingTool
from app.config.settings import settings


@pytest.mark.asyncio
async def test_coding_tool_is_workspace_scoped_and_dry_runs_writes(tmp_path):
    tool = CodingTool(tmp_path)
    preview = await tool.execute({"action": "write", "path": "src/app.py", "content": "print('ok')"})
    assert preview["dry_run"] is True
    assert not (tmp_path / "src/app.py").exists()

    with pytest.raises(PermissionError):
        await tool.execute({"action": "inspect", "path": tmp_path.parent})


@pytest.mark.asyncio
async def test_coding_tool_can_patch_and_rollback_after_approval(tmp_path):
    path = tmp_path / "app.py"
    path.write_text("value = 1\n")
    tool = CodingTool(tmp_path)

    preview = await tool.execute({"action": "patch", "path": "app.py", "old": "1", "new": "2"})
    assert preview["dry_run"] is True
    assert path.read_text() == "value = 1\n"

    await tool.execute({"action": "patch", "path": "app.py", "old": "1", "new": "2", "dry_run": False})
    assert path.read_text() == "value = 2\n"
    await tool.execute({"action": "rollback", "path": "app.py"})
    assert path.read_text() == "value = 1\n"


def test_coding_tool_uses_configured_project_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "project_workspace_path", str(tmp_path))
    assert CodingTool().workspace == tmp_path.resolve()
