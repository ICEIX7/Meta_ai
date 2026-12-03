from app.config.settings import settings
from app.llm.task_router import apply_task_profile
from app.llm.task_router import model_capabilities
from app.llm.task_router import supports_vision
from app.llm.task_router import provider_model
from app.llm.task_router import task_domain


def test_model_capabilities_marks_ollama_vision_models():
    assert supports_vision("ollama", "llava")
    assert "vision" in model_capabilities("ollama", "llava")
    assert "vision" not in model_capabilities("ollama", "qwen2.5:3b")


def test_apply_task_profile_routes_analysis_to_smart(monkeypatch):
    monkeypatch.setattr(settings, "fast_provider", "ollama")
    monkeypatch.setattr(settings, "smart_provider", "ollama")
    monkeypatch.setattr(settings, "ollama_fast_model", "qwen2.5:3b")
    monkeypatch.setattr(settings, "ollama_smart_model", "qwen3:8b")
    monkeypatch.setattr(settings, "llm_profile", "fast")
    monkeypatch.setattr(settings, "llm_provider", "ollama")

    profile = apply_task_profile("browser_analyze", "วิเคราะห์หน้านี้")

    assert profile == "smart"
    assert settings.llm_profile == "smart"
    assert settings.ollama_model == "qwen3:8b"


def test_apply_task_profile_routes_coding_to_reasoning_model(monkeypatch):
    monkeypatch.setattr(settings, "smart_provider", "ollama")
    monkeypatch.setattr(settings, "ollama_smart_model", "qwen3:8b")
    monkeypatch.setattr(settings, "llm_profile", "fast")
    monkeypatch.setattr(settings, "llm_provider", "ollama")

    profile = apply_task_profile("coding_task", "แก้บั๊กและรันทดสอบ")

    assert profile == "smart"
    assert settings.ollama_model == "qwen3:8b"


def test_apply_task_profile_routes_navigation_to_fast(monkeypatch):
    monkeypatch.setattr(settings, "fast_provider", "ollama")
    monkeypatch.setattr(settings, "ollama_fast_model", "qwen2.5:3b")
    monkeypatch.setattr(settings, "llm_profile", "smart")
    monkeypatch.setattr(settings, "llm_provider", "ollama")

    profile = apply_task_profile("open_url", "เปิด youtube")

    assert profile == "fast"
    assert settings.ollama_model == "qwen2.5:3b"


def test_apply_task_profile_routes_voice_to_fast(monkeypatch):
    monkeypatch.setattr(settings, "fast_provider", "ollama")
    monkeypatch.setattr(settings, "ollama_fast_model", "qwen2.5:3b")
    monkeypatch.setattr(settings, "llm_profile", "custom")
    monkeypatch.setattr(settings, "llm_provider", "ollama")

    profile = apply_task_profile("voice_command", "วันนี้อากาศเป็นยังไง")

    assert profile == "fast"
    assert settings.ollama_model == "qwen2.5:3b"


def test_apply_task_profile_routes_complex_voice_to_smart(monkeypatch):
    monkeypatch.setattr(settings, "smart_provider", "ollama")
    monkeypatch.setattr(settings, "ollama_smart_model", "qwen3:8b")
    monkeypatch.setattr(settings, "llm_profile", "fast")
    monkeypatch.setattr(settings, "llm_provider", "ollama")

    profile = apply_task_profile("voice_command", "ช่วยวิเคราะห์และหาสาเหตุบัคนี้")

    assert profile == "smart"
    assert settings.ollama_model == "qwen3:8b"


def test_apply_task_profile_replaces_old_pro_selection_for_analysis(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(settings, "gemini_model", "gemini-2.5-flash")
    monkeypatch.setattr(settings, "gemini_pro_model", "gemini-2.5-pro")
    monkeypatch.setattr(settings, "llm_profile", "pro")
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "smart_provider", "gemini")

    profile = apply_task_profile("browser_analyze", "วิเคราะห์หน้านี้")

    assert profile == "smart"
    assert settings.llm_profile == "smart"
    assert settings.llm_provider == "gemini"
    assert settings.gemini_model == "gemini-2.5-pro"


def test_ordinary_question_does_not_inherit_previous_custom_model(monkeypatch):
    monkeypatch.setattr(settings, "primary_provider", "")
    monkeypatch.setattr(settings, "fast_provider", "ollama")
    monkeypatch.setattr(settings, "llm_profile", "custom")
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "ollama_fast_model", "local-fast")
    assert apply_task_profile("question", "สวัสดี") == "fast"
    assert settings.llm_provider == "ollama"
    assert settings.ollama_model == "local-fast"


def test_missing_smart_credentials_do_not_retain_old_manual_provider(monkeypatch):
    monkeypatch.setattr(settings, "primary_provider", "")
    monkeypatch.setattr(settings, "smart_provider", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "fast_provider", "ollama")
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "llm_profile", "custom")
    assert apply_task_profile("browser_analyze", "วิเคราะห์") == "fast"
    assert settings.llm_provider == "ollama"


def test_openai_smart_profile_uses_reasoning_model(monkeypatch):
    monkeypatch.setattr(settings, "openai_model", "fast-model")
    monkeypatch.setattr(settings, "openai_reasoning_model", "reasoning-model")

    assert provider_model("openai", "fast") == "fast-model"
    assert provider_model("openai", "smart") == "reasoning-model"


def test_compatible_profiles_keep_groq_models_separate(monkeypatch):
    monkeypatch.setattr(settings, "compatible_fast_model", "fast")
    monkeypatch.setattr(settings, "compatible_smart_model", "qwen")
    monkeypatch.setattr(settings, "compatible_pro_model", "gpt-oss")

    assert provider_model("compatible", "fast") == "fast"
    assert provider_model("compatible", "smart") == "qwen"
    assert provider_model("compatible", "pro") == "gpt-oss"


def test_task_domain_separates_transport_from_goal():
    assert task_domain("voice_command", "ช่วยวางแผนวันนี้") == "planning"
    assert task_domain("voice_command", "แซวหน่อย 555") == "playful"
    assert task_domain("browser_control", "กดปุ่มนี้") == "machine_action"
