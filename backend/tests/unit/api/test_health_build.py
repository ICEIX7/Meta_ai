import pytest

from app.api.health import BACKEND_PROTOCOL_VERSION, build_health
from app.config.settings import settings


@pytest.mark.asyncio
async def test_build_reports_both_configured_text_profiles_without_secrets(monkeypatch):
    monkeypatch.setattr(settings, "local_models_only", True)
    monkeypatch.setattr(settings, "ollama_fast_model", "qwen3:8b")
    monkeypatch.setattr(settings, "ollama_smart_model", "another-local-model")
    result = await build_health()
    assert result["protocol"] == BACKEND_PROTOCOL_VERSION
    assert result["local_models_only"] is True
    assert result["local_text_models"] == {"fast": "qwen3:8b", "smart": "another-local-model"}
    assert not any("key" in key or "token" in key for key in result)
