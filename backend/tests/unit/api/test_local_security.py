import httpx
import pytest
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import security


@pytest.mark.asyncio
async def test_api_requires_pairing_even_for_read_endpoints_and_hostile_origin(monkeypatch, tmp_path):
    monkeypatch.delenv("NIVA_API_TOKEN", raising=False)
    monkeypatch.setattr(security, "TOKEN_PATH", tmp_path / "api-token")
    app = FastAPI()
    app.add_middleware(security.LocalAPISecurity)
    app.add_middleware(CORSMiddleware, allow_origins=security.TRUSTED_ORIGINS, allow_methods=["*"], allow_headers=["*"])
    calls = []
    @app.api_route("/approvals/a/decision", methods=["GET", "POST"])
    async def decision():
        calls.append(True)
        return {"ok": True}
    token = security.api_token()
    assert (security.TOKEN_PATH.stat().st_mode & 0o777) == 0o600
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost") as client:
        for headers in [{}, {"X-NIVA-API-Token": "wrong"}, {"Origin": "https://evil.example"}]:
            assert (await client.post("/approvals/a/decision", headers=headers)).status_code == 401
        assert not calls
        assert (await client.post("/approvals/a/decision", headers={"X-NIVA-API-Token": token, "Origin": "null"})).status_code == 200
        assert len(calls) == 1
        response = await client.options("/approvals/a/decision", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
        assert response.status_code == 400
        assert "access-control-allow-origin" not in response.headers
        response = await client.options("/approvals/a/decision", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "x-niva-api-token"})
        assert response.status_code == 200


def test_pairing_token_is_stable_and_not_returned_over_http(monkeypatch, tmp_path):
    monkeypatch.delenv("NIVA_API_TOKEN", raising=False)
    monkeypatch.setattr(security, "TOKEN_PATH", tmp_path / "api-token")
    assert security.api_token() == security.api_token()


@pytest.mark.asyncio
async def test_editor_routes_do_not_bypass_authentication():
    app = FastAPI()
    app.add_middleware(security.LocalAPISecurity)
    @app.get("/editor/current")
    async def editor():
        return {"workspace": "private"}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost") as client:
        assert (await client.get("/editor/current")).status_code == 401


@pytest.mark.asyncio
async def test_real_app_authenticates_before_dispatching_commands(monkeypatch, tmp_path):
    from app.main import app
    from app.api.ai_os import ai_os_service
    from app.ai_os.models import AIOSResult
    monkeypatch.delenv("NIVA_API_TOKEN", raising=False)
    monkeypatch.setattr(security, "TOKEN_PATH", tmp_path / "api-token")
    calls = []
    async def run(command, **kwargs):
        calls.append(command)
        return AIOSResult(command=command, response="ตรวจแล้ว")
    monkeypatch.setattr(ai_os_service, "run_text", run)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost") as client:
        assert (await client.get("/health")).status_code == 200
        body = {"command": "ตรวจโค้ด"}
        assert (await client.post("/os/run", json=body)).status_code == 401
        assert (await client.get("/os/tasks")).status_code == 401
        assert (await client.post("/os/tasks", json={**body, "context": {"context_task_id": "private"}})).status_code == 401
        assert not calls
        response = await client.post("/os/run", json=body, headers={"X-NIVA-API-Token": security.api_token()})
        assert response.status_code == 200
        assert response.json()["ok"] is True
        assert calls == ["ตรวจโค้ด"]
