import asyncio
import pytest
from app.config.settings import settings, isolated_settings


@pytest.mark.asyncio
async def test_concurrent_commands_keep_provider_models_and_fallback_local(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "typhoon")
    monkeypatch.setattr(settings, "ollama_model", "general")
    ready = [asyncio.Event(), asyncio.Event()]
    async def command(index, provider, model):
        with isolated_settings():
            settings.llm_provider = provider
            settings.ollama_model = model
            ready[index].set()
            await ready[1 - index].wait()
            await asyncio.sleep(0)
            assert settings.llm_provider == provider
            assert settings.ollama_model == model
    await asyncio.gather(command(0, "ollama", "coder"), command(1, "openai", "vision"))
    assert settings.llm_provider == "typhoon"
    assert settings.ollama_model == "general"


def test_exception_restores_parent_snapshot_and_defaults(monkeypatch):
    monkeypatch.setattr(settings, "llm_profile", "fast")
    with isolated_settings():
        settings.llm_profile = "smart"
        with pytest.raises(RuntimeError):
            with isolated_settings():
                settings.llm_profile = "custom"
                raise RuntimeError("provider failed")
        assert settings.llm_profile == "smart"
    assert settings.llm_profile == "fast"
