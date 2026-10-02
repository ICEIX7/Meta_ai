import pytest

from app.config.settings import settings
from app.llm import service as service_module
from app.llm.service import LLMService


class FailingCloudProvider:
    async def chat(self, messages, format=None):
        raise RuntimeError("Gemini quota/rate limit hit")


class LocalProvider:
    async def chat(self, messages, format=None):
        return "ตอบจากโมเดลในเครื่องค่ะ"


@pytest.mark.asyncio
async def test_cloud_failure_falls_back_to_local_ollama(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "llm_profile", "custom")
    monkeypatch.setattr(settings, "offline_fallback_enabled", True)
    monkeypatch.setattr(settings, "offline_fallback_provider", "ollama")
    monkeypatch.setattr(service_module, "get_llm_provider", lambda: FailingCloudProvider())
    monkeypatch.setattr(
        service_module,
        "get_llm_provider_by_name",
        lambda _name: LocalProvider(),
    )
    monkeypatch.setattr(service_module, "has_llm_provider_override", lambda: False)

    response = await LLMService().chat([{"role": "user", "content": "สวัสดี"}])

    assert response == "ตอบจากโมเดลในเครื่องค่ะ"
    assert settings.llm_provider == "ollama"
    assert settings.llm_profile == "custom"


@pytest.mark.asyncio
async def test_safety_block_does_not_fallback(monkeypatch):
    class SafetyBlockedProvider:
        async def chat(self, messages, format=None):
            raise RuntimeError("Gemini blocked the response: SAFETY")

    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "offline_fallback_enabled", True)
    monkeypatch.setattr(service_module, "get_llm_provider", lambda: SafetyBlockedProvider())
    monkeypatch.setattr(service_module, "has_llm_provider_override", lambda: False)

    with pytest.raises(RuntimeError, match="SAFETY"):
        await LLMService().chat([{"role": "user", "content": "test"}])


@pytest.mark.asyncio
async def test_error_explains_when_cloud_and_local_are_both_unavailable(monkeypatch):
    class MissingLocalProvider:
        async def chat(self, messages, format=None):
            raise RuntimeError("local model is not installed")

    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "offline_fallback_enabled", True)
    monkeypatch.setattr(service_module, "get_llm_provider", lambda: FailingCloudProvider())
    monkeypatch.setattr(
        service_module,
        "get_llm_provider_by_name",
        lambda _name: MissingLocalProvider(),
    )
    monkeypatch.setattr(service_module, "has_llm_provider_override", lambda: False)

    with pytest.raises(RuntimeError, match="Offline Ollama fallback also failed"):
        await LLMService().chat([{"role": "user", "content": "test"}])
