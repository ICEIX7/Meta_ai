from app.config.settings import apply_llm_profile
from app.config.settings import settings

from app.llm.providers.ollama import ollama_provider
from app.llm.providers.openai import openai_provider
from app.llm.providers.gemini import gemini_provider
from app.llm.providers.typhoon import typhoon_provider
from app.llm.providers.compatible import compatible_provider

_override_provider = None


def set_llm_provider(provider):
    global _override_provider
    _override_provider = provider


def reset_llm_provider():
    global _override_provider
    _override_provider = None


def has_llm_provider_override() -> bool:
    return _override_provider is not None


def get_llm_provider_by_name(provider_name: str):
    providers = {
        "ollama": ollama_provider,
        "openai": openai_provider,
        "gemini": gemini_provider,
        "typhoon": typhoon_provider,
        "compatible": compatible_provider,
    }

    try:
        return providers[provider_name.strip().lower()]
    except KeyError:
        raise RuntimeError(f"Unsupported LLM provider: {provider_name}")


def get_llm_provider():

    if _override_provider is not None:
        return _override_provider

    apply_llm_profile()

    return get_llm_provider_by_name(settings.llm_provider)
