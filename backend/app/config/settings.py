from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from contextlib import contextmanager
from contextvars import ContextVar


class Settings(BaseSettings):

    user_name: str = Field(
        default="ไอซ์",
        validation_alias=AliasChoices("NIVA_USER_NAME", "USER_NAME"),
    )
    llm_provider: str = "typhoon"
    llm_timeout_seconds: float = 30.0
    llm_profile: str = "fast"
    # Legacy API deployments may opt in; the desktop launcher always enables it.
    local_models_only: bool = False
    desktop_cloud_text_only: bool = False
    desktop_cloud_provider: str = 'openai'
    niva_cloud_profile_path: str = ''
    niva_state_directory: str = "data"
    offline_fallback_enabled: bool = True
    offline_fallback_provider: str = "ollama"

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:8b"
    ollama_fast_model: str = "qwen3:8b"
    ollama_smart_model: str = "qwen3:8b"
    ollama_context_tokens: int = Field(default=4096, ge=2048, le=32768)
    ollama_keep_alive_seconds: int = Field(default=60, ge=0, le=300)
    ollama_first_token_timeout_seconds: float = Field(default=8.0, ge=2.0, le=30.0)
    ollama_cold_first_token_timeout_seconds: float = Field(default=18.0, ge=5.0, le=30.0)
    ollama_emergency_model: str = "qwen2.5:3b"
    ollama_vision_model: str = "qwen2.5vl:3b"
    coding_provider: str = ""
    primary_provider: str = ""
    review_provider: str = ""
    review_timeout_seconds: float = Field(default=15, ge=1, le=60)
    coding_model: str = "qwen2.5-coder:7b"
    local_vision_candidate: str = "qwen3-vl:2b"

    openai_api_key: str = ""
    openai_model: str = "gpt-5.6-terra"
    openai_reasoning_model: str = "gpt-5.6-sol"
    openai_realtime_model: str = "gpt-realtime-2.1"
    openai_transcription_model: str = "gpt-transcribe"

    gemini_api_key: str = ""
    gemini_free_tier_confirmed: bool = False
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
    mlx_asr_enabled: bool = False
    mlx_asr_idle_seconds: float = Field(default=60, ge=1, le=300)
    local_asr_pair_enabled: bool = False
    voice_local_only: bool = False
    mlx_asr_python: str = ""
    mlx_asr_model_path: str = ""
    mlx_asr_timeout_seconds: float = Field(default=20, ge=1, le=60)
    asr_primary_timeout_seconds: float = Field(default=12.0, ge=1, le=45)
    asr_multilingual_enabled: bool = True
    asr_ensemble_enabled: bool = False
    asr_fast_path_enabled: bool = True
    asr_accuracy_mode: bool = True
    asr_secondary_timeout_seconds: float = Field(default=8.0, ge=1, le=30)
    asr_require_provider_agreement: bool = False
    whisper_fallback_enabled: bool = True
    whisper_cli_command: str = "whisper-cli"
    whisper_model: str = "large-v3-turbo"
    whisper_language: str = "th"
    whisper_model_path: str = ""
    whisper_vad_model_path: str = ""
    voice_vad_enabled: bool = True
    voice_vad_model_path: str = "data/models/silero_vad.onnx"
    voice_overlap_model_path: str = "data/models/pyannote-segmentation-3.0.onnx"
    voice_vad_threshold: float = Field(default=0.6, ge=0.1, le=0.99)
    voice_vad_min_speech_ms: int = Field(default=256, ge=64, le=2000)

    compatible_api_key: str = ""
    compatible_base_url: str = "https://openrouter.ai/api/v1"
    compatible_model: str = "openai/gpt-oss-20b"
    compatible_fast_model: str = "openai/gpt-oss-20b"
    compatible_smart_model: str = "qwen/qwen3.8-27b"
    compatible_pro_model: str = "openai/gpt-oss-120b"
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
    canva_client_id: str = ""
    canva_client_secret: str = ""
    canva_redirect_uri: str = "http://127.0.0.1:8000/integrations/canva/callback"
    canva_generation_enabled: bool = False

    project_workspace_path: str = ""
    project_index_max_file_bytes: int = 524288
    project_index_max_files: int = 5000
    project_sandbox_timeout_seconds: int = 120
    project_repair_max_attempts: int = 3
    project_agent_max_actions: int = Field(default=20, ge=1, le=100)
    project_agent_timeout_seconds: float = Field(default=180, gt=0, le=1800)
    project_agent_planner: str = "codex_qwen"
    codex_cli_command: str = "codex"
    coding_qwen_model: str = "qwen3:8b"
    coding_qwen_base_url: str = "http://127.0.0.1:11434"

    jev_enabled: bool = True
    jev_api_key: str = ""
    jev_base_url: str = "https://api.typesafe.ai"
    jev_model: str = "jev-latest"
    jev_timeout_seconds: float = 15.0

    memory_db_path: str = "data/niva_memory.sqlite3"
    memory_embedding_provider: str = "local"
    memory_embedding_model: str = "intfloat/multilingual-e5-small"
    memory_embedding_dimensions: int = 384
    retrieval_reranker_model: str = ""
    retrieval_candidate_limit: int = Field(default=24, ge=1, le=64)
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


_base_settings = Settings()
_request_settings: ContextVar[Settings | None] = ContextVar("niva_request_settings", default=None)


class ScopedSettings:
    """Runtime controls update defaults; an active command owns an isolated snapshot."""
    def __getattr__(self, name):
        return getattr(_request_settings.get() or _base_settings, name)

    def __setattr__(self, name, value):
        setattr(_request_settings.get() or _base_settings, name, value)


settings = ScopedSettings()


@contextmanager
def isolated_settings():
    snapshot = (_request_settings.get() or _base_settings).model_copy(deep=True)
    token = _request_settings.set(snapshot)
    try:
        yield snapshot
    finally:
        _request_settings.reset(token)


def apply_llm_profile() -> Settings:
    profile = settings.llm_profile.strip().lower()

    if settings.local_models_only:
        settings.llm_provider = "ollama"
        if profile in {"fast", "smart", "pro"}:
            settings.ollama_model = settings.ollama_fast_model if profile == "fast" else settings.ollama_smart_model
        return settings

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
    elif provider == "compatible":
        settings.compatible_model = (
            settings.compatible_fast_model
            if profile == "fast"
            else settings.compatible_smart_model
            if profile == "smart"
            else settings.compatible_pro_model
        )

    return settings
