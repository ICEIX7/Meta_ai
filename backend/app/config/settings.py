from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    user_name: str = Field(
        default="ไอซ์",
        validation_alias=AliasChoices("NIVA_USER_NAME", "USER_NAME"),
    )
    llm_provider: str = "typhoon"
    llm_timeout_seconds: float = 20.0
    llm_profile: str = "fast"
    offline_fallback_enabled: bool = True
    offline_fallback_provider: str = "ollama"

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:8b"
    ollama_fast_model: str = "qwen2.5:3b"
    ollama_smart_model: str = "qwen3:8b"
    ollama_vision_model: str = "qwen2.5vl:3b"

    openai_api_key: str = ""
    openai_model: str = "gpt-5.6-terra"
    openai_reasoning_model: str = "gpt-5.6-sol"
    openai_realtime_model: str = "gpt-realtime-2.1"
    openai_transcription_model: str = "gpt-transcribe"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_flash_model: str = "gemini-3.5-flash-lite"
    gemini_pro_model: str = "gemini-2.5-pro"
    gemini_live_model: str = "gemini-3.8-live"
    gemini_transcription_model: str = "gemini-3.5-transcribe"

    typhoon_api_key: str = ""
    typhoon_base_url: str = "https://api.opentyphoon.ai/v1"
    typhoon_model: str = "typhoon-v2.1-12b-instruct"
    thai_assistant_enabled: bool = True
    thai_assistant_provider: str = "typhoon"
    thai_assistant_min_confidence: float = 0.82
    asr_timeout_seconds: float = 45.0
    asr_ensemble_enabled: bool = True
    asr_fast_path_enabled: bool = True
    whisper_fallback_enabled: bool = True
    whisper_cli_command: str = "whisper-cli"
    whisper_model: str = "large-v3-turbo"
    whisper_model_path: str = ""
    whisper_vad_model_path: str = ""
    voice_vad_enabled: bool = True
    voice_vad_model_path: str = "data/models/silero_vad.onnx"
    voice_vad_threshold: float = Field(default=0.6, ge=0.1, le=0.99)
    voice_vad_min_speech_ms: int = Field(default=256, ge=64, le=2000)

    compatible_api_key: str = ""
    compatible_base_url: str = "https://openrouter.ai/api/v1"
    compatible_model: str = "openai/gpt-oss-20b"
    compatible_provider_name: str = "OpenAI-compatible"

    fast_provider: str = "typhoon"
    smart_provider: str = "typhoon"
    pro_provider: str = "gemini"

    google_calendar_credentials_path: str = ""
    google_calendar_token_path: str = "data/google_calendar_token.json"
    google_maps_api_key: str = ""
    longdo_map_api_key: str = ""
    longdo_event_feed_url: str = "https://event.longdo.com/feed/json"
    windy_point_forecast_api_key: str = ""
    github_token: str = ""

    project_workspace_path: str = ""
    project_index_max_file_bytes: int = 524288
    project_index_max_files: int = 5000
    project_sandbox_timeout_seconds: int = 120
    project_repair_max_attempts: int = 3
    project_agent_max_actions: int = Field(default=20, ge=1, le=100)
    project_agent_timeout_seconds: float = Field(default=180, gt=0, le=1800)

    jev_enabled: bool = True
    jev_api_key: str = ""
    jev_base_url: str = "https://api.typesafe.ai"
    jev_model: str = "jev-latest"
    jev_timeout_seconds: float = 15.0

    memory_db_path: str = "data/niva_memory.sqlite3"
    memory_embedding_provider: str = "local"
    memory_embedding_model: str = "intfloat/multilingual-e5-small"
    memory_embedding_dimensions: int = 384
    memory_semantic_weight: float = 0.45
    memory_keyword_weight: float = 0.35
    memory_rerank_weight: float = 0.20
    memory_min_relevance: float = 0.20
    memory_topic_gate_enabled: bool = True
    memory_temporary_ttl_minutes: int = 120
    memory_max_context_items: int = 6
    youtube_api_key: str = ""
    web_read_max_chars: int = 20000

    rubase_api_key: str = ""
    rubase_base_url: str = ""
    rubase_run_path: str = "/v1/run"
    rubase_image_model: str = "rubase-ai/nano-banana-pro"
    rubase_video_model: str = ""
    rubase_audio_model: str = ""
    rubase_3d_model: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()


def apply_llm_profile() -> Settings:
    profile = settings.llm_profile.strip().lower()

    if profile not in {"fast", "smart", "pro"}:
        return settings

    provider = {
        "fast": settings.fast_provider,
        "smart": settings.smart_provider,
        "pro": settings.pro_provider,
    }[profile].strip().lower()

    settings.llm_provider = provider

    if provider == "ollama":
        settings.ollama_model = (
            settings.ollama_fast_model
            if profile == "fast"
            else settings.ollama_smart_model
        )
    elif provider == "openai" and profile in {"smart", "pro"}:
        settings.openai_model = settings.openai_reasoning_model
    elif provider == "gemini" and profile in {"smart", "pro"}:
        settings.gemini_model = settings.gemini_pro_model

    return settings
