import pytest

from app.memory import service as service_module
from app.memory.repository import MemoryRepository
from app.tools.memory.tool import MemoryTool


@pytest.mark.asyncio
async def test_memory_tool_manages_typed_memory(monkeypatch):
    repository = MemoryRepository()
    monkeypatch.setattr(service_module, "memory_repository", repository)
    tool = MemoryTool()

    created = await tool.execute({
        "action": "remember",
        "content": "ผู้ใช้ชอบคำตอบสั้น",
        "memory_type": "preference",
    })
    found = await tool.execute({"action": "search", "query": "คำตอบสั้น"})
    deleted = await tool.execute({"action": "forget", "memory_id": created["id"]})

    assert created["memory_type"] == "preference"
    assert found[0]["id"] == created["id"]
    assert deleted == {"deleted": True}
