import asyncio
import httpx
import pytest
from fastapi import FastAPI
from app.api.security import LocalAPISecurity
from app.config.settings import settings


@pytest.mark.asyncio
async def test_http_commands_isolate_settings_but_runtime_controls_persist(monkeypatch):
    monkeypatch.setenv("NIVA_API_TOKEN", "test-token")
    monkeypatch.setattr(settings, "llm_provider", "typhoon")
    app = FastAPI()
    app.add_middleware(LocalAPISecurity)
    events = {name: asyncio.Event() for name in ("ollama", "openai")}
    @app.post("/chat/{provider}")
    async def chat(provider: str):
        settings.llm_provider = provider
        events[provider].set()
        await events["openai" if provider == "ollama" else "ollama"].wait()
        return {"provider": settings.llm_provider}
    @app.post("/runtime/models/select")
    async def select():
        settings.llm_provider = "compatible"
        return {"provider": settings.llm_provider}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost", headers={"X-NIVA-API-Token": "test-token"}) as client:
        left, right = await asyncio.wait_for(asyncio.gather(client.post("/chat/ollama"), client.post("/chat/openai")), timeout=3)
        assert left.json()["provider"] == "ollama"
        assert right.json()["provider"] == "openai"
        assert settings.llm_provider == "typhoon"
        assert (await client.post("/runtime/models/select")).status_code == 200
        assert settings.llm_provider == "compatible"
