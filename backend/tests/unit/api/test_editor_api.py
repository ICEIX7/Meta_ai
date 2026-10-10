import httpx
import pytest
from fastapi import FastAPI

from app.api import editor as api
from app.editor.service import EditorContextService


@pytest.mark.asyncio
async def test_authenticated_editor_http_flow_and_restart(tmp_path, monkeypatch):
    service = EditorContextService(tmp_path / "token")
    monkeypatch.setattr(api, "editor_context_service", service)
    monkeypatch.setattr(api.workspace_service, "state", lambda: {"current": str(tmp_path)})
    (tmp_path / "main.py").write_text("print(1)")
    app = FastAPI()
    app.include_router(api.router, prefix="/editor")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.post("/editor/session")).status_code == 403
        headers = {"X-NIVA-Editor-Token": service.token()}
        session = (await client.post("/editor/session", headers=headers)).json()["session_id"]
        payload = {"session_id": session, "workspace": str(tmp_path), "path": "main.py", "version": 100, "content": "print(2)", "dirty": True}
        shared = await client.post("/editor/context", headers=headers, json=payload)
        assert shared.status_code == 200
        metadata = (await client.get("/editor/current")).json()
        assert "content" not in metadata
        assert metadata["workspace"] == str(tmp_path.resolve())
        assert service.resolve(metadata["id"], tmp_path)["content"] == "print(2)"
        new_session = (await client.post("/editor/session", headers=headers)).json()["session_id"]
        assert (await client.post("/editor/context", headers=headers, json=payload)).status_code == 409
        with pytest.raises(RuntimeError, match="unsaved"):
            service.assert_saved(tmp_path, tmp_path / "main.py")
        payload.update(session_id=new_session, version=1, dirty=False)
        assert (await client.post("/editor/context", headers=headers, json=payload)).status_code == 200
        service.assert_saved(tmp_path, tmp_path / "main.py")
        payload.update(path="../outside.py")
        assert (await client.post("/editor/context", headers=headers, json=payload)).status_code == 409


@pytest.mark.asyncio
async def test_disconnect_heartbeat_and_revoke_fail_closed(tmp_path, monkeypatch):
    from app.editor import service as editor_module
    now = [100.0]
    monkeypatch.setattr(editor_module.time, "monotonic", lambda: now[0])
    service = EditorContextService(tmp_path / "token")
    (tmp_path / "main.py").write_text("print(1)")
    session = service.start_session()["session_id"]
    payload = {"session_id": session, "workspace": str(tmp_path), "path": "main.py", "version": 1, "content": "print(1)"}
    shared = service.publish(payload, tmp_path)
    now[0] += 13
    with pytest.raises(RuntimeError, match="disconnected"):
        service.assert_saved(tmp_path, tmp_path / "main.py")
    service.heartbeat(session)
    with pytest.raises(ValueError, match="changed"):
        service.resolve(shared["id"], tmp_path)
    shared = service.publish(payload, tmp_path)
    service.revoke(session)
    with pytest.raises(ValueError, match="changed"):
        service.resolve(shared["id"], tmp_path)
