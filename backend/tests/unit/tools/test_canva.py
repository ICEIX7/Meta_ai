import asyncio
import base64
import hashlib
import json
import time
from urllib.parse import parse_qs, urlparse
import httpx
import pytest
from app.config.settings import settings
from app.integrations.canva import CanvaService
from app.executor.verifier import tool_result_verifier


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setattr(settings, "canva_client_id", "test-client")
    monkeypatch.setattr(settings, "canva_client_secret", "test-secret")
    monkeypatch.setattr(settings, "canva_redirect_uri", "http://127.0.0.1:8000/integrations/canva/callback")


@pytest.mark.asyncio
async def test_pkce_state_replay_expiry_and_private_token_storage(configured, tmp_path):
    calls = []
    def respond(request):
        calls.append(request)
        assert str(request.url) == "https://api.canva.com/rest/v1/oauth/token"
        return httpx.Response(200, json={"access_token": "access", "refresh_token": "refresh", "expires_in": 3600})
    service = CanvaService(tmp_path / "tokens", httpx.MockTransport(respond))
    params = parse_qs(urlparse(service.begin()["url"]).query)
    state = params["state"][0]
    verifier = service.pending[state]["verifier"]
    expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    assert params["code_challenge"] == [expected]
    assert verifier not in params.values()
    with pytest.raises(ValueError):
        await service.callback("code", "wrong-state")
    assert not calls
    await service.callback("code", state)
    assert (service.token_path.stat().st_mode & 0o777) == 0o600
    assert service.status()["connected"]
    assert "access_token" not in service.status()
    with pytest.raises(ValueError):
        await service.callback("code", state)
    assert len(calls) == 1
    state = parse_qs(urlparse(service.begin()["url"]).query)["state"][0]
    service.pending[state]["expires"] = time.monotonic() - 1
    with pytest.raises(ValueError):
        await service.callback("code", state)


@pytest.mark.asyncio
async def test_concurrent_calls_refresh_once_and_never_forward_credentials_to_redirect(configured, tmp_path):
    counts = {"token": 0}
    def respond(request):
        if request.url.path.endswith("/oauth/token"):
            counts["token"] += 1
            return httpx.Response(200, json={"access_token": "new", "refresh_token": "rotated", "expires_in": 3600})
        assert request.headers["authorization"] == "Bearer new"
        return httpx.Response(302, headers={"location": "https://evil.example"})
    service = CanvaService(tmp_path / "tokens", httpx.MockTransport(respond))
    service._save({"access_token": "old", "refresh_token": "old-refresh", "expires_in": -1})
    results = await asyncio.gather(service.request("GET", "/designs"), service.request("GET", "/designs"), return_exceptions=True)
    assert counts["token"] == 1
    assert all(isinstance(item, RuntimeError) for item in results)
    assert json.loads(service.token_path.read_text())["refresh_token"] == "rotated"


@pytest.mark.asyncio
async def test_generation_requires_approval_and_distinguishes_job_from_design(configured, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "canva_generation_enabled", True)
    service = CanvaService(tmp_path / "tokens")
    calls = []
    async def request(method, path, **kwargs):
        calls.append(path)
        return {"job": {"id": "job-1", "status": "in_progress"}}
    monkeypatch.setattr(service, "request", request)
    with pytest.raises(PermissionError):
        await service.generate("presentation", False)
    assert not calls
    accepted = await service.generate("presentation", True)
    assert not accepted["design_created"]
    assert tool_result_verifier.verify("canva.generate", accepted)["passed"]
    pending = await service.generation_status("job-1")
    assert not pending["design_created"]
    async def success(*args, **kwargs):
        return {"job": {"id": "job-1", "status": "success", "result": {"design": {"id": "design-1"}}}}
    monkeypatch.setattr(service, "request", success)
    completed = await service.generation_status("job-1")
    assert completed["design_created"]
    assert tool_result_verifier.verify("canva.generation_status", completed)["passed"]
    with pytest.raises(ValueError):
        await service.generation_status("../oauth/token")


def test_unconfigured_and_invalid_redirect_fail_closed(monkeypatch, tmp_path):
    service = CanvaService(tmp_path / "tokens")
    monkeypatch.setattr(settings, "canva_client_id", "")
    with pytest.raises(ValueError):
        service.begin()
    monkeypatch.setattr(settings, "canva_client_id", "client")
    monkeypatch.setattr(settings, "canva_client_secret", "secret")
    monkeypatch.setattr(settings, "canva_redirect_uri", "https://evil.example/callback")
    with pytest.raises(ValueError):
        service.begin()
