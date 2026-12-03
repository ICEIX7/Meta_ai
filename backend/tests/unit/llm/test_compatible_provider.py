from types import SimpleNamespace

import pytest

from app.config.settings import settings
from app.llm.cloud_text import CloudQuotaUnavailable, reset_quota
from app.llm.providers.compatible import CompatibleProvider


class Client:
    calls = 0

    def __init__(self, **kwargs):
        assert kwargs["follow_redirects"] is False
        assert kwargs["trust_env"] is False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    async def post(self, url, **kwargs):
        type(self).calls += 1
        assert url == "https://api.groq.com/openai/v1/chat/completions"
        assert kwargs["json"]["model"] == "qwen/qwen3.8-27b"
        return SimpleNamespace(status_code=429)


@pytest.mark.asyncio
async def test_groq_free_429_is_cooled_down_without_second_network_call(monkeypatch):
    for name, value in {
        "desktop_cloud_text_only": True,
        "local_models_only": False,
        "desktop_cloud_provider": "compatible",
        "compatible_provider_name": "Groq Free",
        "compatible_api_key": "test-only-not-real",
        "compatible_base_url": "https://api.groq.com/openai/v1",
        "compatible_model": "qwen/qwen3.8-27b",
        "compatible_smart_model": "qwen/qwen3.8-27b",
        "compatible_pro_model": "openai/gpt-oss-120b",
    }.items():
        monkeypatch.setattr(settings, name, value)
    Client.calls = 0
    try:
        provider = CompatibleProvider(client_factory=Client)
        for _ in range(2):
            with pytest.raises(CloudQuotaUnavailable, match="Groq"):
                await provider.chat([{"role": "user", "content": "test"}])
        assert Client.calls == 1
    finally:
        reset_quota()
