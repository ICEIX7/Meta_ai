import pytest

from app.tools.filesystem.tool import FilesystemTool


@pytest.mark.asyncio
async def test_filesystem_write_read_list_exists(tmp_path):
    tool = FilesystemTool()
    file_path = tmp_path / "notes" / "todo.txt"

    write_result = await tool.execute(
        {
            "action": "write",
            "path": str(file_path),
            "content": "ship it",
        }
    )

    read_result = await tool.execute(
        {
            "action": "read",
            "path": str(file_path),
        }
    )

    list_result = await tool.execute(
        {
            "action": "list",
            "path": str(file_path.parent),
        }
    )

    exists_result = await tool.execute(
        {
            "action": "exists",
            "path": str(file_path),
        }
    )

    assert write_result["bytes"] == len("ship it")
    assert read_result["content"] == "ship it"
    assert list_result["entries"] == ["todo.txt"]
    assert exists_result["exists"] is True


@pytest.mark.asyncio
async def test_filesystem_requires_known_action():
    tool = FilesystemTool()

    with pytest.raises(ValueError):
        await tool.execute(
            {
                "action": "delete",
                "path": "anything",
            }
        )
