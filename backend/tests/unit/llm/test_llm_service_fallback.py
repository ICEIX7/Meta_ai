import httpx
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


@pytest.mark.asyncio
async def test_groq_free_quota_failure_falls_back_to_local(monkeypatch):
    from app.llm.cloud_text import CloudQuotaUnavailable

    class GroqQuotaProvider:
        async def chat(self, messages, format=None):
            raise CloudQuotaUnavailable("Groq free quota")

    monkeypatch.setattr(settings, "llm_provider", "compatible")
    monkeypatch.setattr(settings, "compatible_provider_name", "Groq Free")
    monkeypatch.setattr(settings, "offline_fallback_enabled", True)
    monkeypatch.setattr(settings, "offline_fallback_provider", "ollama")
    monkeypatch.setattr(service_module, "get_llm_provider", lambda: GroqQuotaProvider())
    monkeypatch.setattr(service_module, "get_llm_provider_by_name", lambda _name: LocalProvider())
    monkeypatch.setattr(service_module, "has_llm_provider_override", lambda: False)

    response = await LLMService().chat([{"role": "user", "content": "วิเคราะห์งานนี้"}])

    assert response == "ตอบจากโมเดลในเครื่องค่ะ"
    assert settings.llm_provider == "ollama"


@pytest.mark.asyncio
async def test_slow_local_text_is_rescued_by_authorized_groq_free(monkeypatch):
    class SlowLocalProvider:
        async def chat(self, messages, format=None):
            raise httpx.ReadTimeout("first token deadline")

    class GroqProvider:
        async def chat(self, messages, format=None):
            assert settings.compatible_model == settings.compatible_smart_model
            assert sum(len(item["content"]) for item in messages) <= 12000
            assert messages[-1]["content"] == "FPGA คืออะไร"
            return "ตอบจาก Groq Free ค่ะ"

    for key, value in {
        "llm_provider": "ollama",
        "desktop_cloud_text_only": True,
        "desktop_cloud_provider": "compatible",
        "compatible_provider_name": "Groq Free",
        "compatible_api_key": "test-only-not-real",
        "compatible_base_url": "https://api.groq.com/openai/v1",
        "compatible_smart_model": "qwen/qwen3.8-27b",
    }.items():
        monkeypatch.setattr(settings, key, value)
    monkeypatch.setattr(service_module, "get_llm_provider", lambda: SlowLocalProvider())
    monkeypatch.setattr(service_module, "get_llm_provider_by_name", lambda _name: GroqProvider())
    monkeypatch.setattr(service_module, "has_llm_provider_override", lambda: False)

    response = await LLMService().chat([
        {"role": "system", "content": "policy " * 1300},
        {"role": "assistant", "content": "old-history " * 2000},
        {"role": "system", "content": "current guidance"},
        {"role": "user", "content": "FPGA คืออะไร"},
    ])

    assert response == "ตอบจาก Groq Free ค่ะ"
    assert settings.llm_provider == "compatible"
    assert settings.llm_profile == "smart"


@pytest.mark.asyncio
async def test_groq_quota_during_slow_local_rescue_uses_emergency_local_model(monkeypatch):
    from app.llm.cloud_text import CloudQuotaUnavailable

    class SlowLocalProvider:
        async def chat(self, messages, format=None):
            raise httpx.ReadTimeout("first token deadline")

    class GroqQuotaProvider:
        async def chat(self, messages, format=None):
            raise CloudQuotaUnavailable("Groq free quota")

    class EmergencyLocalProvider:
        async def chat(self, messages, format=None):
            assert settings.llm_provider == "ollama"
            assert settings.llm_profile == "custom"
            assert settings.ollama_model == "qwen2.5:3b"
            assert sum(len(item["content"]) for item in messages) <= 6000
            return "ตอบจาก Qwen 3B ในเครื่องค่ะ"

    for key, value in {
        "llm_provider": "ollama",
        "desktop_cloud_text_only": True,
        "desktop_cloud_provider": "compatible",
        "compatible_provider_name": "Groq Free",
        "compatible_api_key": "test-only-not-real",
        "compatible_base_url": "https://api.groq.com/openai/v1",
        "compatible_smart_model": "qwen/qwen3.8-27b",
        "ollama_emergency_model": "qwen2.5:3b",
    }.items():
        monkeypatch.setattr(settings, key, value)
    monkeypatch.setattr(service_module, "get_llm_provider", lambda: SlowLocalProvider())

    def provider(name):
        return GroqQuotaProvider() if name == "compatible" else EmergencyLocalProvider()

    monkeypatch.setattr(service_module, "get_llm_provider_by_name", provider)
    monkeypatch.setattr(service_module, "has_llm_provider_override", lambda: False)

    response = await LLMService().chat([
        {"role": "system", "content": "policy " * 1300},
        {"role": "assistant", "content": "old-history " * 1000},
        {"role": "user", "content": "FPGA คืออะไร"},
    ])

    assert response == "ตอบจาก Qwen 3B ในเครื่องค่ะ"
    assert settings.llm_provider == "ollama"
    assert settings.ollama_model == "qwen2.5:3b"


@pytest.mark.asyncio
async def test_slow_local_does_not_use_unapproved_compatible_endpoint(monkeypatch):
    class SlowLocalProvider:
        async def chat(self, messages, format=None):
            raise httpx.ReadTimeout("first token deadline")

    for key, value in {
        "llm_provider": "ollama",
        "desktop_cloud_text_only": True,
        "desktop_cloud_provider": "compatible",
        "compatible_provider_name": "Other provider",
        "compatible_api_key": "test-only-not-real",
        "compatible_base_url": "https://example.test/v1",
    }.items():
        monkeypatch.setattr(settings, key, value)
    monkeypatch.setattr(service_module, "get_llm_provider", lambda: SlowLocalProvider())
    monkeypatch.setattr(service_module, "has_llm_provider_override", lambda: False)

    with pytest.raises(httpx.ReadTimeout):
        await LLMService().chat([{"role": "user", "content": "test"}])


def test_cloud_rescue_compaction_preserves_small_prompts_unchanged():
    messages = [{"role": "system", "content": "policy"}, {"role": "user", "content": "hello"}]
    assert LLMService._compact_cloud_rescue_messages(messages) == messages
