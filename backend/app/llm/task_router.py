from app.config.settings import settings


VISION_MARKERS = (
    "llava",
    "vision",
    "moondream",
    "minicpm-v",
    "minicpmv",
    "qwen-vl",
    "qwen2-vl",
    "qwen2.5vl",
    "qwen2.5-vl",
    "bakllava",
)


def task_domain(intent: str, command: str) -> str:
    """Classify the user's goal independently from the input transport."""
    lowered = command.strip().lower()
    if any(marker in lowered for marker in ("แซว", "เล่นมุก", "คุยเล่น", "ด่า", "555", "joke", "banter")):
        return "playful"
    if intent in {"open_url", "browser_search", "browser_control", "desktop_app", "spreadsheet_edit", "coding_task", "remember", "traffic_query"}:
        return "machine_action"
    if any(marker in lowered for marker in ("วางแผน", "แพลน", "ขั้นตอน", "plan", "schedule", "routine")):
        return "planning"
    if intent in {"browser_analyze", "medical_reference", "vision_command", "question"}:
        return "knowledge"
    return "conversation"


def apply_task_profile(
    intent: str,
    command: str,
) -> str:
    """Route obvious tasks to the most suitable configured profile.

    This mutates runtime settings intentionally; the dashboard already exposes
    the selected mode as mutable runtime state.
    """

    if intent == "vision_command" and provider_configured("gemini"):
        settings.llm_profile = "smart"
        settings.llm_provider = "gemini"
        settings.gemini_model = settings.gemini_pro_model
        return "smart"

    if intent == "voice_command":
        return _apply_profile(_voice_profile(command))

    if intent in {"open_url", "browser_search", "browser_control", "desktop_app", "remember", "traffic_query"}:
        return _apply_profile("fast")

    if settings.llm_profile.strip().lower() == "pro":
        return _apply_profile("pro")

    if intent in {"browser_analyze", "vision_command", "medical_reference", "spreadsheet_edit", "coding_task"}:
        return _apply_profile("smart")

    lowered = command.lower()
    if any(term in lowered for term in ("วิเคราะห์", "สรุป", "analyze", "summarize", "plan", "วางแผน")):
        return _apply_profile("smart")

    return settings.llm_profile


def _voice_profile(command: str) -> str:
    """Spoken input is a transport, not a measure of task complexity."""
    lowered = command.strip().lower()
    smart_markers = (
        "วิเคราะห์", "เปรียบเทียบ", "วางแผน", "อธิบายละเอียด", "หาสาเหตุ",
        "แก้โค้ด", "ออกแบบ", "สรุปเอกสาร", "ข้อดีข้อเสีย",
        "analyze", "compare", "plan", "debug", "design", "explain why",
    )
    if any(marker in lowered for marker in smart_markers):
        return "smart"
    return "fast"


def provider_model(
    provider: str,
    profile: str | None = None,
) -> str:
    normalized = provider.strip().lower()

    if normalized == "ollama":
        if profile == "fast":
            return settings.ollama_fast_model
        if profile == "smart":
            return settings.ollama_smart_model
        return settings.ollama_model

    if normalized == "openai":
        if profile in {"smart", "pro"}:
            return settings.openai_reasoning_model
        return settings.openai_model

    if normalized == "gemini":
        if profile == "fast":
            return settings.gemini_flash_model
        if profile in {"smart", "pro"}:
            return settings.gemini_pro_model
        return settings.gemini_model

    if normalized == "typhoon":
        return settings.typhoon_model

    if normalized == "compatible":
        return settings.compatible_model

    return "unsupported"


def provider_configured(
    provider: str,
) -> bool:
    normalized = provider.strip().lower()

    if normalized == "ollama":
        return True
    if normalized == "openai":
        return bool(settings.openai_api_key)
    if normalized == "gemini":
        return bool(settings.gemini_api_key)
    if normalized == "typhoon":
        return bool(settings.typhoon_api_key)
    if normalized == "compatible":
        return bool(settings.compatible_api_key)
    return False


def model_capabilities(
    provider: str,
    model: str,
) -> list[str]:
    normalized = provider.strip().lower()
    lowered_model = model.lower()
    capabilities = ["text"]

    if normalized == "ollama":
        capabilities.extend(["local", "private"])
        if "2.5:3b" in lowered_model or "3b" in lowered_model:
            capabilities.append("fast")
        if "8b" in lowered_model or "qwen3" in lowered_model:
            capabilities.append("reasoning")
    elif normalized in {"openai", "gemini", "compatible"}:
        capabilities.extend(["cloud", "reasoning"])
    elif normalized == "typhoon":
        capabilities.extend(["cloud", "thai"])

    if supports_vision(provider, model):
        capabilities.append("vision")

    return sorted(set(capabilities))


def supports_vision(
    provider: str,
    model: str,
) -> bool:
    normalized = provider.strip().lower()
    lowered_model = model.lower()

    if normalized == "gemini":
        return provider_configured("gemini")

    if normalized == "openai":
        return provider_configured("openai") and any(
            marker in lowered_model
            for marker in ("gpt-4", "gpt-5", "vision", "4o")
        )

    if normalized == "ollama":
        return any(marker in lowered_model for marker in VISION_MARKERS)

    return False


def _apply_profile(
    profile: str,
) -> str:
    if profile not in {"fast", "smart", "pro"}:
        return settings.llm_profile

    provider = {
        "fast": settings.fast_provider,
        "smart": settings.smart_provider,
        "pro": settings.pro_provider,
    }[profile].strip().lower()

    if not provider_configured(provider):
        return settings.llm_profile

    settings.llm_profile = profile
    settings.llm_provider = provider

    if provider == "ollama":
        settings.ollama_model = provider_model(provider, profile)
    elif provider == "openai":
        settings.openai_model = provider_model(provider, profile)
    elif provider == "gemini":
        settings.gemini_model = provider_model(provider, profile)
    elif provider == "typhoon":
        settings.typhoon_model = provider_model(provider, profile)
    elif provider == "compatible":
        settings.compatible_model = provider_model(provider, profile)

    return settings.llm_profile
