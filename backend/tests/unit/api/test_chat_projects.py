import httpx
import pytest
from fastapi import FastAPI
from app.api import runtime
from app.runtime.workspaces import WorkspaceService
from app.config.settings import settings


@pytest.mark.asyncio
async def test_http_chat_projects_do_not_inherit_or_replace_each_other(tmp_path, monkeypatch):
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir(); second.mkdir()
    service = WorkspaceService(tmp_path / "state.json")
    monkeypatch.setattr(settings, "project_workspace_path", "")
    monkeypatch.setattr(runtime, "workspace_service", service)
    app = FastAPI()
    app.include_router(runtime.router, prefix="/runtime")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        denied = await client.post("/runtime/projects/bind", json={"path": str(first), "context_task_id": "a"})
        assert denied.status_code == 403
        for chat_id, path in [("a", first), ("b", second)]:
            response = await client.post("/runtime/projects/bind", json={"path": str(path), "context_task_id": chat_id, "approved": True})
            assert response.status_code == 200
        assert (await client.get("/runtime/projects?chat_id=a")).json()["current"] == str(first)
        assert (await client.get("/runtime/projects?chat_id=b")).json()["current"] == str(second)
        assert (await client.get("/runtime/projects?chat_id=new")).json()["current"] is None
        assert (await client.get("/runtime/projects")).json()["current"] is None
        await client.post("/runtime/projects/bind", json={"path": "", "context_task_id": "a", "approved": True})
        assert (await client.get("/runtime/projects?chat_id=a")).json()["current"] is None
        assert (await client.get("/runtime/projects?chat_id=b")).json()["current"] == str(second)
