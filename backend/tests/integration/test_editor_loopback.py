import os
import socket
import threading
import time

import httpx
import pytest
import uvicorn
from fastapi import FastAPI

from app.api import editor as api
from app.editor import service as editor_module
from app.editor.service import EditorContextService
from app.tools.coding.tool import CodingTool
from app.api.security import LocalAPISecurity


@pytest.mark.skipif(os.environ.get("NIVA_LIVE_LOOPBACK_TEST") != "1", reason="Explicit local HTTP listener test")
@pytest.mark.asyncio
async def test_editor_over_real_loopback_http_protects_owner_files(tmp_path, monkeypatch):
    service = EditorContextService(tmp_path / "token")
    monkeypatch.setattr(api, "editor_context_service", service)
    monkeypatch.setattr(editor_module, "editor_context_service", service)
    monkeypatch.setattr(api.workspace_service, "state", lambda: {"current": str(tmp_path)})
    source = tmp_path / "main.py"
    source.write_text("print(1)")
    app = FastAPI()
    app.add_middleware(LocalAPISecurity)
    app.include_router(api.router, prefix="/editor")
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 5
        while not server.started:
            if time.monotonic() > deadline:
                raise AssertionError("Local editor HTTP server did not start")
            time.sleep(0.01)
        async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=3) as client:
            headers = {"X-NIVA-Editor-Token": service.token()}
            assert (await client.post("/editor/session")).status_code == 401
            session = (await client.post("/editor/session", headers=headers)).json()["session_id"]
            payload = {"session_id": session, "workspace": str(tmp_path), "path": "main.py", "version": 1, "dirty": True, "content": "print('unsaved')"}
            shared = await client.post("/editor/context", headers=headers, json=payload)
            assert shared.status_code == 200
            assert (await client.get("/editor/current", headers=headers)).json()["dirty"]
            tool = CodingTool(tmp_path)
            await tool.execute({"action": "inspect", "path": "main.py"})
            with pytest.raises(RuntimeError, match="unsaved"):
                await tool.execute({"action": "write", "path": "main.py", "content": "print(2)", "dry_run": False})
            payload.update(version=2, dirty=False, metadata_only=True)
            assert (await client.post("/editor/context", headers=headers, json=payload)).status_code == 200
            assert not (await client.get("/editor/current", headers=headers)).json()["available"]
            await tool.execute({"action": "write", "path": "main.py", "content": "print(2)", "dry_run": False})
            assert source.read_text() == "print(2)"
            source.write_text("owner change")
            with pytest.raises(RuntimeError, match="changed"):
                await tool.execute({"action": "write", "path": "main.py", "content": "overwrite", "dry_run": False})
            assert source.read_text() == "owner change"
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        listener.close()
        assert not thread.is_alive()
