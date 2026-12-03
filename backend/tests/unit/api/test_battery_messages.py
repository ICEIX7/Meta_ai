import json
import httpx
import pytest
from fastapi import HTTPException
from app.language import battery_messages as module
from app.api.runtime import BatteryMessageRequest, full_charge_message
from app.config.settings import settings

MESSAGE = "ไอซ์คะ แบตเต็มเรียบร้อยแล้วค่ะ ถอดสายชาร์จได้เมื่อสะดวกนะคะ"


@pytest.mark.asyncio
async def test_cloud_battery_wording_does_not_wake_local_model(monkeypatch):
    from app.llm import factory
    monkeypatch.setattr(settings,'desktop_cloud_text_only',True)
    monkeypatch.setattr(settings,'desktop_cloud_provider','typhoon')
    monkeypatch.setattr(settings,'local_models_only',False)
    calls=[]
    class Provider:
        async def chat(self,messages,format):
            calls.append(True)
            return json.dumps({'text':MESSAGE})
    def selected(provider):
        assert provider=='typhoon'
        return Provider()
    monkeypatch.setattr(factory,'get_llm_provider_by_name',selected)
    def unexpected(request):
        pytest.fail('Cloud mode must not wake a local LLM for battery wording')
    real=httpx.AsyncClient
    monkeypatch.setattr(module.httpx,'AsyncClient',lambda **kwargs:real(transport=httpx.MockTransport(unexpected),**kwargs))
    assert await full_charge_message(BatteryMessageRequest())=={'text':MESSAGE,'source':'cloud_model'}
    assert calls==[True]


@pytest.mark.asyncio
async def test_local_model_generates_wording_without_changing_profiles(monkeypatch):
    previous = settings.llm_profile, settings.llm_provider, settings.ollama_model
    monkeypatch.setattr(settings, "ollama_base_url", "http://127.0.0.1:11434")
    def handler(request):
        payload = json.loads(request.content)
        assert payload["model"] == settings.ollama_fast_model
        assert payload["stream"] is False
        assert payload["format"]["required"] == ["text"]
        assert json.loads(payload["messages"][1]["content"])["avoid"] == ["old wording"]
        return httpx.Response(200, json={"message": {"content": json.dumps({"text": MESSAGE})}})
    real = httpx.AsyncClient
    monkeypatch.setattr(module.httpx, "AsyncClient", lambda **kwargs: real(transport=httpx.MockTransport(handler), **kwargs))
    response = await full_charge_message(BatteryMessageRequest(round=2, recent=["old wording"]))
    assert response == {"text": MESSAGE, "source": "local_model"}
    assert (settings.llm_profile, settings.llm_provider, settings.ollama_model) == previous


@pytest.mark.parametrize("text", [MESSAGE, "ข่าวดีค่ะ ชาร์จเต็มแล้ว ถอดสายชาร์จตอนสะดวกนะคะ"])
def test_valid_wording_requires_facts_and_avoids_recent_repetition(text):
    assert module.valid_message(text, [])
    assert not module.valid_message(text, [text])


@pytest.mark.parametrize("text", ["แบตเต็มแล้ว ถอดสายชาร์จทันที ไม่งั้นระเบิดค่ะ", "แบต 80 เปอร์เซ็นต์ ถอดสายได้แล้ว", "แบตเต็ม 100% ถอดสายก่อนแบตเสื่อม", "เปิดเว็บนี้เลย", MESSAGE + " 50%"])
def test_unsupported_facts_and_alarmist_claims_are_rejected(text):
    assert not module.valid_message(text, [])


@pytest.mark.asyncio
async def test_nonlocal_backend_is_never_contacted(monkeypatch):
    monkeypatch.setattr(settings, "ollama_base_url", "https://example.com")
    assert await module.generate_full_charge_message([], 1) is None


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["bad_json", "timeout"])
async def test_model_timeout_and_bad_json_allow_fallback(monkeypatch, failure):
    monkeypatch.setattr(settings, "ollama_base_url", "http://127.0.0.1:11434")
    def handler(request):
        if failure == "timeout":
            raise httpx.ReadTimeout("model too slow", request=request)
        return httpx.Response(200, json={"message": {"content": "not json"}})
    real = httpx.AsyncClient
    monkeypatch.setattr(module.httpx, "AsyncClient", lambda **kwargs: real(transport=httpx.MockTransport(handler), **kwargs))
    assert await module.generate_full_charge_message([], 1) is None


@pytest.mark.asyncio
async def test_oversized_history_is_rejected_before_generation():
    with pytest.raises(HTTPException):
        await full_charge_message(BatteryMessageRequest(recent=["x" * 241]))
