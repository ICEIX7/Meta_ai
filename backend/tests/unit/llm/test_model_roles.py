import pytest

from app.config.settings import settings
from app.ai_os.models import AIOSResult
from app.llm.review import review_result
from app.llm.task_router import apply_task_profile


def test_specialist_precedes_primary_and_provider_model_agree(monkeypatch):
    from app.llm.factory import get_llm_provider
    from app.llm.task_router import provider_model
    for key, value in {"primary_provider":"openai", "openai_api_key":"test", "coding_provider":"ollama", "coding_model":"test-coder", "ollama_model":"general", "llm_provider":"openai", "llm_profile":"custom"}.items():
        monkeypatch.setattr(settings,key,value)
    apply_task_profile("coding_task", "แก้โค้ด")
    get_llm_provider()
    assert settings.llm_provider == "ollama"
    assert provider_model(settings.llm_provider,settings.llm_profile) == "test-coder"


@pytest.mark.asyncio
async def test_specialist_model_does_not_leak_into_next_general_task(monkeypatch):
    from app.ai_os.service import AIOSService
    service = AIOSService()
    for key,value in {"coding_provider":"compatible", "coding_model":"coder", "compatible_model":"general", "compatible_api_key":"test", "primary_provider":"compatible", "llm_provider":"compatible", "llm_profile":"custom"}.items():
        monkeypatch.setattr(settings,key,value)
    async def run(*args):
        apply_task_profile("coding_task", "แก้โค้ด")
        assert settings.compatible_model == "coder"
        return AIOSResult(command="แก้โค้ด", intent={"intent":"coding_task"})
    monkeypatch.setattr(service,"_run_text_unlocked",run)
    await service._run_text_scoped("แก้โค้ด",request_context={"assistant_mode":"auto"})
    apply_task_profile("question", "อธิบาย")
    assert settings.compatible_model == "general"


def test_primary_routes_actions_local_and_complex_to_one_provider(monkeypatch):
    for key, value in {"primary_provider": "openai", "openai_api_key": "test", "llm_provider": "typhoon", "llm_profile": "fast", "ollama_model": "test"}.items():
        monkeypatch.setattr(settings, key, value)
    apply_task_profile("coding_task", "แก้โค้ด")
    assert settings.llm_provider == "openai"
    assert settings.llm_profile == "custom"
    apply_task_profile("open_url", "เปิดเว็บ")
    assert settings.llm_provider == "ollama"


@pytest.mark.asyncio
async def test_review_requires_explicit_consent_and_is_read_only(monkeypatch):
    from app.llm import review as module
    monkeypatch.setattr(settings, "review_provider", "compatible")
    monkeypatch.setattr(settings, "compatible_api_key", "test")
    calls = []
    class Reviewer:
        async def chat(self, messages):
            calls.append(messages)
            return "ยังไม่มีหลักฐานการทดสอบ"
    monkeypatch.setattr(module, "get_llm_provider_by_name", lambda _: Reviewer())
    result = AIOSResult(command="ตรวจโค้ด", response="ผลหลัก", intent={"intent": "coding_task"},
        context={"runtime_route": {"provider": "openai"}, "request": {"context_share_approved": True}})
    await review_result(result)
    assert not calls
    result.context["request"]["secondary_review_approved"] = True
    await review_result(result)
    assert len(calls) == 1 and result.ok and result.actions == []
    assert "ความเห็นจากโมเดลผู้ตรวจ" in result.response
    result.context["request"]["local_only"] = True
    await review_result(result)
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_reviewer_failure_preserves_primary_result(monkeypatch):
    from app.llm import review as module
    monkeypatch.setattr(settings, "review_provider", "ollama")
    class Broken:
        async def chat(self, messages):
            raise RuntimeError("unavailable")
    monkeypatch.setattr(module, "get_llm_provider_by_name", lambda _: Broken())
    result = AIOSResult(command="ตรวจเว็บ", response="ผลหลัก", intent={"intent": "browser_analyze"},
        context={"runtime_route": {"provider": "openai"}, "request": {
            "context_share_approved": True, "secondary_review_approved": True}})
    await review_result(result)
    assert result.ok and result.response.startswith("ผลหลัก")
    assert "หมดเวลา" in result.response
