import asyncio
import pytest
from app.llm.local_queue import local_inference_queue, LocalInferenceInterrupted
from app.llm.providers.ollama import OllamaProvider
from app.llm.service import LLMService


@pytest.mark.asyncio
async def test_provider_yields_to_voice_without_cancelling_parent_or_retrying(monkeypatch):
    import app.llm.providers.ollama as module
    import app.llm.service as service_module
    started=asyncio.Event()
    closed=asyncio.Event()
    calls=[]
    class Client:
        def __init__(self,**kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self,*args): closed.set()
        async def post(self,*args,**kwargs):
            calls.append('generate')
            started.set()
            await asyncio.Event().wait()
    monkeypatch.setattr(module.httpx,'AsyncClient',Client)
    monkeypatch.setattr(service_module,'get_llm_provider',lambda:OllamaProvider())
    monkeypatch.setattr(service_module,'get_llm_provider_by_name',lambda _:pytest.fail('Interrupted generation must not fall back or retry'))
    request=asyncio.create_task(LLMService().chat([{'role':'user','content':'คิดคำตอบ'}]))
    await started.wait()
    async with local_inference_queue().slot(priority=0,timeout=.1):
        pass
    with pytest.raises(LocalInferenceInterrupted): await request
    assert request.cancelling()==0
    assert closed.is_set()
    assert calls==['generate']


@pytest.mark.asyncio
async def test_thai_understanding_does_not_hide_interruption_and_start_another_model(monkeypatch):
    import app.language.thai_assistant as module
    from app.language.thai_assistant import ThaiLanguageAssistant
    from app.config.settings import settings
    class Provider:
        async def chat(self,**kwargs):
            raise LocalInferenceInterrupted('voice')
    monkeypatch.setattr(settings,'thai_assistant_enabled',True)
    monkeypatch.setattr(module,'get_llm_provider_by_name',lambda _:Provider())
    with pytest.raises(LocalInferenceInterrupted):
        await ThaiLanguageAssistant().understand('เล่าเรื่องให้ฟัง')
