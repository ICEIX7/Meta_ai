import httpx
import pytest
from fastapi import HTTPException

from app.ai_os.models import AIOSResult
from app.api import runtime as runtime_module
from app.config.settings import settings
from app.runtime.models import DesktopAppRequest
from app.runtime.models import RuntimeModelSelectRequest
from app.runtime.models import RuntimeProfileSelectRequest
from app.runtime.models import VisionAnalyzeRequest
from app.runtime.models import VoiceCommandRequest


@pytest.mark.asyncio
async def test_voice_evaluation_requires_owner_labels_and_does_not_save(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Evaluation must not persist audio or teach itself")
    monkeypatch.setattr(runtime_module.memory_service, "remember", unexpected)
    data = {"cases": [{"expected": "", "actual": "Yeah", "decision": "accept", "latency_ms": 10}]}
    with pytest.raises(HTTPException) as denied:
        await runtime_module.runtime_evaluate_voice(runtime_module.VoiceEvaluationRequest(**data))
    assert denied.value.status_code == 403
    report = await runtime_module.runtime_evaluate_voice(runtime_module.VoiceEvaluationRequest(**data, approved=True))
    assert report["false_submissions_on_silence"] == 1
    assert report["settings_changed"] is False


@pytest.mark.asyncio
async def test_reviewer_selection_requires_owner_and_configured_provider(monkeypatch):
    monkeypatch.setattr(settings, "review_provider", "")
    with pytest.raises(HTTPException) as denied:
        await runtime_module.select_reviewer(runtime_module.ReviewerSelection(provider="ollama"))
    assert denied.value.status_code == 403
    with pytest.raises(HTTPException) as unsupported:
        await runtime_module.select_reviewer(runtime_module.ReviewerSelection(provider="invented", approved=True))
    assert unsupported.value.status_code == 400
    result = await runtime_module.select_reviewer(runtime_module.ReviewerSelection(provider="ollama", approved=True))
    assert result["provider"] == "ollama"
    assert result["requires_per_chat_consent"]


@pytest.mark.asyncio
async def test_voice_dictionary_requires_explicit_confirmation(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Unapproved correction was saved")

    monkeypatch.setattr(runtime_module.memory_service, "remember", unexpected)
    with pytest.raises(HTTPException) as error:
        await runtime_module.runtime_save_voice_correction(runtime_module.VoiceCorrectionRequest(
            heard="เอสพี", correct="ESP32",
        ))
    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_voice_dictionary_saves_owner_terms_exactly(monkeypatch):
    from types import SimpleNamespace
    saved = {}

    def remember(content, **kwargs):
        saved.update(kwargs)
        return SimpleNamespace(id=42)

    monkeypatch.setattr(runtime_module.memory_service, "remember", remember)
    result = await runtime_module.runtime_save_voice_correction(runtime_module.VoiceCorrectionRequest(
        heard="เอสพี", correct="ESP32 MQTT", approved=True,
    ))
    assert result == {"ok": True, "id": 42}
    assert saved["metadata"]["correct"] == "ESP32 MQTT"
    assert saved["metadata"]["verified"] is True
    for heard, correct in [(" ", "test"), ("test", "test")]:
        with pytest.raises(HTTPException) as error:
            await runtime_module.runtime_save_voice_correction(runtime_module.VoiceCorrectionRequest(
                heard=heard, correct=correct, approved=True,
            ))
        assert error.value.status_code == 400


@pytest.mark.asyncio
async def test_runtime_models_and_select_provider(monkeypatch):
    monkeypatch.setattr(settings, "ollama_model", "qwen2.5:3b")
    monkeypatch.setattr(settings, "llm_profile", "custom")
    models = await runtime_module.runtime_models()

    assert {item.provider for item in models.models} == {"ollama", "openai", "gemini", "typhoon", "compatible"}
    assert {item.id for item in models.profiles} == {"fast", "smart", "pro"}
    ollama = next(item for item in models.models if item.provider == "ollama")
    assert ollama.model == "qwen2.5:3b"
    assert "text" in ollama.capabilities
    assert ollama.vision is False

    selected = await runtime_module.runtime_select_model(
        RuntimeModelSelectRequest(provider="ollama")
    )

    assert selected.current == "ollama"


@pytest.mark.asyncio
async def test_runtime_selects_fast_profile(monkeypatch):
    monkeypatch.setattr(settings, "typhoon_api_key", "test-key")
    monkeypatch.setattr(settings, "fast_provider", "typhoon")
    selected = await runtime_module.runtime_select_profile(
        RuntimeProfileSelectRequest(profile="fast")
    )

    assert selected.active_profile == "fast"
    assert selected.current == "typhoon"
    assert next(item for item in selected.models if item.provider == "typhoon").model == "typhoon-v2.1-12b-instruct"


@pytest.mark.asyncio
async def test_runtime_selects_gemini_pro_profile(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(settings, "gemini_model", "gemini-2.5-flash")
    monkeypatch.setattr(settings, "gemini_pro_model", "gemini-2.5-pro")
    monkeypatch.setattr(settings, "llm_provider", "ollama")
    monkeypatch.setattr(settings, "llm_profile", "fast")

    selected = await runtime_module.runtime_select_profile(
        RuntimeProfileSelectRequest(profile="pro")
    )

    assert selected.active_profile == "pro"
    assert selected.current == "gemini"
    assert settings.gemini_model == "gemini-2.5-pro"
    assert next(item for item in selected.profiles if item.id == "pro").model == "gemini-2.5-pro"


@pytest.mark.asyncio
async def test_runtime_rejects_unknown_provider():
    with pytest.raises(HTTPException) as exc:
        await runtime_module.runtime_select_model(
            RuntimeModelSelectRequest(provider="unknown")
        )

    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_runtime_rejects_unconfigured_provider(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "")

    with pytest.raises(HTTPException) as exc:
        await runtime_module.runtime_select_model(
            RuntimeModelSelectRequest(provider="gemini")
        )

    assert exc.value.status_code == 400
    assert "not configured" in exc.value.detail


@pytest.mark.asyncio
async def test_runtime_selects_custom_gemini_model(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(settings, "gemini_model", "gemini-2.5-pro")
    monkeypatch.setattr(settings, "llm_provider", "ollama")
    monkeypatch.setattr(settings, "llm_profile", "fast")

    selected = await runtime_module.runtime_select_model(
        RuntimeModelSelectRequest(
            provider="gemini",
            model="gemini-custom-future-model",
        )
    )

    assert selected.current == "gemini"
    assert selected.active_profile == "custom"
    assert next(item for item in selected.models if item.provider == "gemini").model == "gemini-custom-future-model"


@pytest.mark.asyncio
async def test_runtime_selects_custom_typhoon_model(monkeypatch):
    monkeypatch.setattr(settings, "typhoon_api_key", "test-key")
    monkeypatch.setattr(settings, "typhoon_model", "typhoon-v2.1-12b-instruct")
    monkeypatch.setattr(settings, "llm_provider", "ollama")
    monkeypatch.setattr(settings, "llm_profile", "fast")

    selected = await runtime_module.runtime_select_model(
        RuntimeModelSelectRequest(
            provider="typhoon",
            model="typhoon-custom-future-model",
        )
    )

    assert selected.current == "typhoon"
    assert selected.active_profile == "custom"
    assert next(item for item in selected.models if item.provider == "typhoon").model == "typhoon-custom-future-model"


@pytest.mark.asyncio
async def test_runtime_desktop_requires_approval():
    with pytest.raises(HTTPException) as exc:
        await runtime_module.runtime_open_app(
            DesktopAppRequest(app="Notes", approved=False)
        )

    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_runtime_desktop_open_uses_service(monkeypatch):
    async def fake_open_app(app, approved):
        return {
            "ok": True,
            "action": "open_app",
            "app": app,
            "message": f"{app} opened",
        }

    monkeypatch.setattr(runtime_module.runtime_service, "open_app", fake_open_app)

    response = await runtime_module.runtime_open_app(
        DesktopAppRequest(app="Notes", approved=True)
    )

    assert response["message"] == "Notes opened"


@pytest.mark.asyncio
async def test_runtime_voice_command(monkeypatch):
    async def fake_voice_command(transcript, checkpoint):
        return AIOSResult(
            command=transcript,
            response="voice done",
        )

    monkeypatch.setattr(
        runtime_module.runtime_service,
        "run_voice_command",
        fake_voice_command,
    )

    response = await runtime_module.runtime_voice_command(
        VoiceCommandRequest(transcript="open browser", checkpoint=True)
    )

    assert response.response == "voice done"


@pytest.mark.asyncio
async def test_runtime_vision_analyze_uses_configured_vision_provider(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(settings, "gemini_model", "gemini-chat-test")
    monkeypatch.setattr(settings, "gemini_flash_model", "gemini-vision-test")

    async def fake_run_vision_analysis(provider, model, image_data, gesture_hint, frame):
        assert provider == "gemini"
        assert model == "gemini-vision-test"
        assert gesture_hint == "uploaded plate"
        assert frame["received"] is True
        return "เป็นภาพป้ายทะเบียนรถ มีตัวอักษรบางส่วนที่อ่านได้"

    monkeypatch.setattr(
        runtime_module.runtime_service,
        "_run_vision_analysis",
        fake_run_vision_analysis,
    )

    response = await runtime_module.runtime_vision_analyze(
        VisionAnalyzeRequest(
            image_data="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAAB",
            gesture_hint="uploaded plate",
        )
    )

    assert response.ok is True
    assert response.gesture == "uploaded plate"
    assert response.provider == "gemini"
    assert response.model == "gemini-vision-test"
    assert "ป้ายทะเบียนรถ" in response.analysis


@pytest.mark.asyncio
async def test_runtime_vision_analyze_uses_installed_ollama_vision_model(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "ollama")
    monkeypatch.setattr(settings, "ollama_model", "qwen3:8b")
    monkeypatch.setattr(settings, "ollama_vision_model", "llava")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "openai_api_key", "")

    async def fake_installed_ollama_models():
        return {"qwen3:8b", "llava"}

    async def fake_run_vision_analysis(provider, model, image_data, gesture_hint, frame):
        assert provider == "ollama"
        assert model == "llava"
        assert gesture_hint == "uploaded plate"
        assert frame["received"] is True
        return "วิเคราะห์จาก llava แล้ว เห็นป้ายทะเบียนบางส่วน"

    monkeypatch.setattr(
        runtime_module.runtime_service,
        "_installed_ollama_models",
        fake_installed_ollama_models,
    )
    monkeypatch.setattr(
        runtime_module.runtime_service,
        "_run_vision_analysis",
        fake_run_vision_analysis,
    )

    response = await runtime_module.runtime_vision_analyze(
        VisionAnalyzeRequest(
            image_data="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAAB",
            gesture_hint="uploaded plate",
        )
    )

    assert response.ok is True
    assert response.provider == "ollama"
    assert response.model == "llava"
    assert "llava" in response.analysis


@pytest.mark.asyncio
async def test_runtime_vision_analyze_falls_back_to_local_vision(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "quota-exhausted")
    monkeypatch.setattr(settings, "gemini_flash_model", "gemini-vision-test")
    monkeypatch.setattr(settings, "openai_api_key", "")
    monkeypatch.setattr(settings, "ollama_vision_model", "moondream")

    async def fake_installed_ollama_models():
        return {"moondream"}

    calls = []

    async def fake_run_vision_analysis(provider, model, image_data, gesture_hint, frame):
        calls.append((provider, model))
        if provider == "gemini":
            raise RuntimeError("quota exhausted")
        return "วิเคราะห์รูปด้วยโมเดล local สำเร็จค่ะ"

    monkeypatch.setattr(runtime_module.runtime_service, "_installed_ollama_models", fake_installed_ollama_models)
    monkeypatch.setattr(runtime_module.runtime_service, "_run_vision_analysis", fake_run_vision_analysis)

    response = await runtime_module.runtime_vision_analyze(
        VisionAnalyzeRequest(
            image_data="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAAB",
            gesture_hint="uploaded image",
        )
    )

    assert calls == [
        ("gemini", "gemini-vision-test"),
        ("ollama", "moondream"),
    ]
    assert response.ok is True
    assert response.provider == "ollama"
    assert response.model == "moondream"
    assert "โมเดล local" in response.analysis


def test_vision_provider_exhaustion_detects_quota_and_rate_limits():
    request = httpx.Request("POST", "https://generativelanguage.googleapis.com/test")
    response = httpx.Response(429, request=request)
    rate_limit = httpx.HTTPStatusError("too many requests", request=request, response=response)

    assert runtime_module.runtime_service._vision_provider_exhausted(rate_limit) is True
    assert runtime_module.runtime_service._vision_provider_exhausted(RuntimeError("quota exhausted")) is True
    assert runtime_module.runtime_service._vision_provider_exhausted(RuntimeError("bad image")) is False


@pytest.mark.asyncio
async def test_runtime_vision_analyze_explains_text_only_model(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "ollama")
    monkeypatch.setattr(settings, "ollama_model", "qwen2.5:3b")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "openai_api_key", "")

    async def fake_installed_ollama_models():
        return set()

    monkeypatch.setattr(
        runtime_module.runtime_service,
        "_installed_ollama_models",
        fake_installed_ollama_models,
    )

    response = await runtime_module.runtime_vision_analyze(
        VisionAnalyzeRequest(
            image_data="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAAB",
            gesture_hint="uploaded image",
        )
    )

    assert response.ok is False
    assert response.analysis is None
    assert "text-only" in response.summary
    assert "qwen2.5:3b" in response.summary
