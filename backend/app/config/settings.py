from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    llm_provider: str = "ollama"
    llm_timeout_seconds: float = 20.0
    llm_profile: str = "fast"

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:8b"
    ollama_fast_model: str = "qwen2.5:3b"
    ollama_smart_model: str = "qwen3:8b"
    ollama_vision_model: str = "llava"

    openai_api_key: str = ""
    openai_model: str = "gpt-5"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_flash_model: str = "gemini-2.5-flash"
    gemini_pro_model: str = "gemini-2.5-pro"

    typhoon_api_key: str = ""
    typhoon_base_url: str = "https://api.opentyphoon.ai/v1"
    typhoon_model: str = "typhoon-v2.1-12b-instruct"

    compatible_api_key: str = ""
    compatible_base_url: str = "https://openrouter.ai/api/v1"
    compatible_model: str = "openai/gpt-oss-20b"
    compatible_provider_name: str = "OpenAI-compatible"

    fast_provider: str = "ollama"
    smart_provider: str = "ollama"

    memory_db_path: str = "data/niva_memory.sqlite3"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()


def apply_llm_profile() -> Settings:
    profile = settings.llm_profile.strip().lower()

    if profile not in {"fast", "smart", "pro"}:
        return settings

    if profile == "pro":
        provider = "gemini"
    else:
        provider = (
            settings.fast_provider
            if profile == "fast"
            else settings.smart_provider
        ).strip().lower()

    settings.llm_provider = provider

    if provider == "ollama":
        settings.ollama_model = (
            settings.ollama_fast_model
            if profile == "fast"
            else settings.ollama_smart_model
        )
    elif provider == "gemini" and profile == "pro":
        settings.gemini_model = settings.gemini_pro_model

    return settings
