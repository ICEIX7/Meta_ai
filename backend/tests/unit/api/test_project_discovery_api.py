from datetime import datetime, UTC

import httpx
import pytest
from fastapi import FastAPI

from app.api import runtime, editor, security
from app.editor import service as editor_module
from app.editor.service import EditorContextService
from app.runtime.workspaces import WorkspaceService


@pytest.mark.asyncio
async def test_spoken_project_wrapper_can_bind_read_context_without_editor(tmp_path, monkeypatch):
    from app.runtime import project_discovery
    monkeypatch.setattr(project_discovery.Path, "home", lambda: tmp_path)
    root = tmp_path / "Desktop" / "all work" / "Smart_Fram_IOT" / "ICT22467_SmartEggFarm"
    root.mkdir(parents=True)
    (root / ".git").mkdir()
    workspaces = WorkspaceService(tmp_path / "state.json")
    bridge = EditorContextService(tmp_path / "editor-token")
    monkeypatch.setattr(runtime, "workspace_service", workspaces)
    monkeypatch.setattr(editor_module, "editor_context_service", bridge)
    monkeypatch.setattr(security, "api_token", lambda: "test-api")
    monkeypatch.setattr(workspaces, "_rebind", lambda *args: pytest.fail("Discovery must not execute or rebind tools"))
    app = FastAPI()
    app.add_middleware(security.LocalAPISecurity)
    app.include_router(runtime.router, prefix="/runtime")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        result = await client.post("/runtime/projects/discover", headers={"X-NIVA-API-Token": "test-api"}, json={
            "context_task_id": "smart-farm-chat", "bind": True,
            "command": "นี่ว่าช่วยดูโค้ดในสมาร์ทฟาร์ม IOT หน่อย",
            "context": {"context_sources": {"foreground": True, "editor": False}},
        })
    assert result.status_code == 200
    assert result.json()["current"] == str(root)
    assert result.json()["write_permission_granted"] is False
    assert workspaces.state("other-chat")["current"] is None


@pytest.mark.asyncio
async def test_paired_workspace_bootstraps_discovery_without_granting_write(tmp_path, monkeypatch):
    root = tmp_path / "new-project"
    root.mkdir()
    (root / ".git").mkdir()
    workspaces = WorkspaceService(tmp_path / "state.json")
    bridge = EditorContextService(tmp_path / "editor-token")
    monkeypatch.setattr(runtime, "workspace_service", workspaces)
    monkeypatch.setattr(editor_module, "editor_context_service", bridge)
    monkeypatch.setattr(editor, "editor_context_service", bridge)
    monkeypatch.setattr(security, "api_token", lambda: "test-api")
    monkeypatch.setattr(workspaces, "_rebind", lambda *args: pytest.fail("Discovery must not rebind executing tools"))
    app = FastAPI()
    app.add_middleware(security.LocalAPISecurity)
    app.include_router(runtime.router, prefix="/runtime")
    app.include_router(editor.router, prefix="/editor")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.post("/editor/workspace", json={"workspace": str(root)})).status_code == 401
        assert (await client.post("/editor/workspace", headers={"X-NIVA-Editor-Token": bridge.token()}, json={"workspace": str(root)})).status_code == 200
        assert not workspaces.is_authorized(str(root))
        body = {"context_task_id": "chat-a", "bind": True, "context": {"desktop_context": {
            "available": True, "appName": "Code", "windowTitle": "main.py - new-project", "observedAt": datetime.now(UTC).isoformat()}}}
        assert (await client.post("/runtime/projects/discover", json=body)).status_code == 401
        response = await client.post("/runtime/projects/discover", headers={"X-NIVA-API-Token": "test-api"}, json=body)
        assert response.status_code == 200
        result = response.json()
        assert result["discovery"]["status"] == "resolved"
        assert result["current"] == str(root)
        assert result["write_permission_granted"] is False
        assert workspaces.state("chat-b")["current"] is None
        assert bridge.snapshot is None


def test_editor_workspace_observation_persists_without_leaking_buffer(tmp_path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    (root / "package.json").write_text("{}")
    bridge = EditorContextService(tmp_path / "editor-token")
    bridge.observe_workspace(str(root))
    assert bridge.workspace_metadata()["workspace"] == str(root)
    assert "content" not in bridge.workspace_metadata()
    monkeypatch.setattr(bridge, "workspace_seen", 0)
    metadata = bridge.workspace_metadata()
    assert metadata["available"] is True
    assert metadata["connected"] is False
    assert metadata["stale"] is True
    restored = EditorContextService(tmp_path / "editor-token")
    assert restored.workspace_metadata()["workspace"] == str(root)


@pytest.mark.asyncio
async def test_nested_editor_buffer_is_normalized_to_authorized_git_root(tmp_path, monkeypatch):
    root = tmp_path / 'repo'
    folder = root / 'frontend'
    folder.mkdir(parents=True)
    (root / '.git').mkdir()
    (folder / 'app.ts').write_text('original')
    bridge = EditorContextService(tmp_path / 'token')
    monkeypatch.setattr(editor, 'editor_context_service', bridge)
    monkeypatch.setattr(editor.workspace_service, 'is_authorized', lambda value: str(value) == str(root))
    token = bridge.token()
    data = editor.EditorSnapshot(workspace=str(folder), path='app.ts', content='unsaved', dirty=True, version=1)
    result = editor.publish_editor(data, token)
    assert result['workspace'] == str(root)
    assert result['path'] == 'frontend/app.ts'
    assert bridge.snapshot['content'] == 'unsaved'
    assert (folder / 'app.ts').read_text() == 'original'
