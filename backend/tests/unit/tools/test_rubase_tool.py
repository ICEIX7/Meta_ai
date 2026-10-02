import httpx
import pytest

from app.config.settings import settings
from app.tools.rubase.tool import RubaseTool


@pytest.mark.asyncio
async def test_rubase_status_reports_missing_configuration(monkeypatch):
    monkeypatch.setattr(settings, "rubase_api_key", "")
    monkeypatch.setattr(settings, "rubase_base_url", "")

    result = await RubaseTool().execute({"action": "status"})

    assert result["configured"] is False
    assert "RUBASE_API_KEY" in result["message"]


@pytest.mark.asyncio
async def test_rubase_generate_uses_configured_endpoint_without_exposing_key(monkeypatch):
    monkeypatch.setattr(settings, "rubase_api_key", "secret-key")
    monkeypatch.setattr(settings, "rubase_base_url", "https://api.rubase.example")
    monkeypatch.setattr(settings, "rubase_run_path", "/v1/run")
    monkeypatch.setattr(settings, "rubase_image_model", "rubase-ai/nano-banana-pro")

    async def handler(request: httpx.Request):
        assert request.url == "https://api.rubase.example/v1/run"
        assert request.headers["Authorization"] == "Bearer secret-key"
        assert b'"model":"rubase-ai/nano-banana-pro"' in request.content
        assert b'"prompt"' in request.content
        return httpx.Response(200, json={"url": "https://cdn.example/output.png"})

    tool = RubaseTool(transport=httpx.MockTransport(handler))
    result = await tool.execute({"action": "generate", "kind": "image", "prompt": "Bangkok skyline"})

    assert result["provider"] == "rubase"
    assert result["output"]["url"].endswith("output.png")
    assert "secret-key" not in str(result)
