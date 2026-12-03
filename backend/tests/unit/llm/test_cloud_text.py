import json
import pytest
from app.config.settings import settings, isolated_settings
from app.llm.local_policy import require_model_access, LocalModelPolicyError
from app.llm.task_router import provider_configured, apply_task_profile, supports_vision
from app.llm.cloud_text import configure,status


def configure_test(monkeypatch,tmp_path):
    path=tmp_path/'cloud-text.json'
    path.write_text(json.dumps({'version':1,'enabled':False,'api_key':'test-only-not-real'}))
    for key,value in dict(desktop_cloud_text_only=True,local_models_only=True,voice_local_only=True,
                          openai_api_key='test-only-not-real',niva_cloud_profile_path=str(path),
                          llm_profile='fast',llm_provider='ollama',primary_provider='',fast_provider='ollama',
                          smart_provider='ollama',pro_provider='ollama',coding_provider='ollama',coding_model='qwen3:8b').items():
        monkeypatch.setattr(settings,key,value)
    return path


def test_consent_persists_and_only_opens_text_openai(monkeypatch,tmp_path):
    path=configure_test(monkeypatch,tmp_path)
    with pytest.raises(LocalModelPolicyError):require_model_access('openai')
    assert configure(True)['enabled'] is True
    require_model_access('openai','https://api.openai.com/v1')
    for provider,endpoint in [('gemini',''),('typhoon',''),('compatible',''),('fish',''),('openai','https://evil.test/v1'),('ollama','http://remote.test')]:
        with pytest.raises(LocalModelPolicyError):require_model_access(provider,endpoint)
    assert not provider_configured('gemini')
    assert not supports_vision('openai','gpt-6.1-sol')
    assert settings.voice_local_only is True
    assert 'api_key' not in str(status())
    assert json.loads(path.read_text())['enabled'] is True
    assert path.stat().st_mode&0o777==0o600
    assert apply_task_profile('voice_command','คุยกันหน่อย')=='custom'
    assert settings.llm_provider=='openai'
    assert configure(False)['enabled'] is False
    with pytest.raises(LocalModelPolicyError):require_model_access('openai')


def test_disabling_cloud_revokes_even_an_existing_command_snapshot(monkeypatch,tmp_path):
    configure_test(monkeypatch,tmp_path);configure(True)
    with isolated_settings():
        from app.config.settings import _base_settings
        monkeypatch.setattr(_base_settings,'local_models_only',True)
        with pytest.raises(LocalModelPolicyError):require_model_access('openai')


def test_free_cloud_allows_only_official_typhoon_text_and_no_paid_fallback(monkeypatch,tmp_path):
    configure_test(monkeypatch,tmp_path)
    monkeypatch.setattr(settings,'desktop_cloud_provider','typhoon')
    monkeypatch.setattr(settings,'typhoon_api_key','test-only-not-real')
    monkeypatch.setattr(settings,'typhoon_model','typhoon-v2.5-30b-a3b-instruct')
    result=configure(True)
    assert result['free_tier'] is True
    assert result['provider']=='typhoon'
    require_model_access('typhoon','https://api.opentyphoon.ai/v1')
    for provider,endpoint in [('openai','https://api.openai.com/v1'),('gemini',''),('typhoon','https://api.together.xyz/v1'),('typhoon','https://api.opentyphoon.ai.evil.test/v1')]:
        with pytest.raises(LocalModelPolicyError):require_model_access(provider,endpoint)
    assert not provider_configured('openai')
    assert not settings.offline_fallback_enabled
    for intent in ['question','voice_command','coding_task','open_url']:
        apply_task_profile(intent,'ช่วยทำงานนี้')
        assert settings.llm_provider=='typhoon'
    assert settings.voice_local_only


def test_free_gemini_remains_flash_for_reasoning_coding_and_hermes(monkeypatch,tmp_path):
    configure_test(monkeypatch,tmp_path)
    monkeypatch.setattr(settings,'desktop_cloud_provider','gemini')
    monkeypatch.setattr(settings,'gemini_api_key','test-key-not-real')
    monkeypatch.setattr(settings,'gemini_free_tier_confirmed',True)
    for name in ['gemini_model','gemini_flash_model','gemini_pro_model']:
        monkeypatch.setattr(settings,name,'old-model')
    result=configure(True)
    assert result['free_tier']
    assert not result['billing_verified_by_app']
    require_model_access('gemini','https://generativelanguage.googleapis.com/v1beta')
    for intent in ['question','voice_command','coding_task','spreadsheet_edit']:
        apply_task_profile(intent,'วิเคราะห์งานนี้')
        assert settings.llm_provider=='gemini'
        assert settings.gemini_model=='gemini-3.6-flash'
    assert not settings.offline_fallback_enabled
    assert not supports_vision('gemini','gemini-3.6-flash')
    assert settings.voice_local_only
    for provider, endpoint in [('openai',''),('typhoon',''),('gemini','https://evil.test/v1beta'),('gemini','https://generativelanguage.googleapis.com/v1')]:
        with pytest.raises(LocalModelPolicyError):
            require_model_access(provider,endpoint)


def test_groq_free_uses_local_fast_cloud_smart_and_local_fallback(monkeypatch,tmp_path):
    configure_test(monkeypatch,tmp_path)
    monkeypatch.setattr(settings,'desktop_cloud_provider','compatible')
    monkeypatch.setattr(settings,'compatible_api_key','test-only-not-real')
    monkeypatch.setattr(settings,'compatible_provider_name','Groq Free')
    monkeypatch.setattr(settings,'compatible_base_url','https://api.groq.com/openai/v1')
    monkeypatch.setattr(settings,'compatible_fast_model','openai/gpt-oss-20b')
    monkeypatch.setattr(settings,'compatible_smart_model','qwen/qwen3.8-27b')
    monkeypatch.setattr(settings,'compatible_pro_model','openai/gpt-oss-120b')
    result=configure(True)
    assert result['free_tier'] is True
    assert result['provider']=='compatible'
    require_model_access('compatible','https://api.groq.com/openai/v1')
    for endpoint in ['https://api.groq.com/v1','https://api.groq.com.evil.test/openai/v1','https://openrouter.ai/api/v1']:
        with pytest.raises(LocalModelPolicyError):
            require_model_access('compatible',endpoint)
    assert settings.fast_provider=='ollama'
    assert settings.smart_provider=='compatible'
    assert settings.pro_provider=='compatible'
    assert settings.coding_provider=='compatible'
    assert settings.coding_model=='openai/gpt-oss-120b'
    assert settings.offline_fallback_enabled
    assert apply_task_profile('open_url','เปิดยูทูบ')=='fast'
    assert settings.llm_provider=='ollama'
    assert apply_task_profile('browser_analyze','วิเคราะห์หน้านี้')=='smart'
    assert settings.llm_provider=='compatible'
    assert settings.compatible_model=='qwen/qwen3.8-27b'
    assert apply_task_profile('coding_task','แก้บั๊กและทดสอบ')=='custom'
    assert settings.compatible_model=='openai/gpt-oss-120b'


@pytest.mark.asyncio
async def test_free_quota_limit_cools_down_without_retrying_or_paid_fallback(monkeypatch,tmp_path):
    from app.llm.providers.typhoon import TyphoonProvider
    from app.llm.cloud_text import CloudQuotaUnavailable, reset_quota
    configure_test(monkeypatch,tmp_path)
    monkeypatch.setattr(settings,'desktop_cloud_provider','typhoon')
    monkeypatch.setattr(settings,'typhoon_api_key','test-only-not-real')
    monkeypatch.setattr(settings,'typhoon_model','typhoon-v2.5-30b-a3b-instruct')
    configure(True)
    calls=[]
    class Client:
        def __init__(self,**kwargs):
            assert kwargs['follow_redirects'] is False
            assert kwargs['trust_env'] is False
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def post(self,*args,**kwargs):
            from types import SimpleNamespace
            calls.append(True)
            return SimpleNamespace(status_code=429)
    try:
        provider=TyphoonProvider(client_factory=Client)
        for _ in range(2):
            with pytest.raises(CloudQuotaUnavailable,match='โควตาฟรี'):
                await provider.chat([{'role':'user','content':'test'}])
        assert len(calls)==1
        assert not settings.offline_fallback_enabled
    finally:reset_quota()


@pytest.mark.asyncio
async def test_cloud_switch_requires_transport_confirmation(monkeypatch,tmp_path):
    import httpx
    from fastapi import FastAPI
    from app.api.runtime import router
    configure_test(monkeypatch,tmp_path)
    app=FastAPI();app.include_router(router,prefix='/runtime')
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as client:
        assert (await client.post('/runtime/cloud-text',json={'enabled':True})).status_code==403
        response=await client.post('/runtime/cloud-text',json={'enabled':True,'approved':True})
        assert response.json()['enabled'] is True
        assert 'api_key' not in response.text


@pytest.mark.asyncio
async def test_exhausted_credit_is_explicit_and_not_retried_or_silently_fallback(monkeypatch,tmp_path):
    from app.llm.providers.openai import OpenAIProvider
    from app.llm.cloud_text import CloudQuotaUnavailable,reset_quota
    from app.llm.service import LLMService
    configure_test(monkeypatch,tmp_path);configure(True)
    calls=[]
    class Response:
        status_code=429
        def json(self):return {'error':{'type':'insufficient_quota','code':'credit_balance_exhausted'}}
    class Client:
        def __init__(self,**kwargs):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def post(self,*args,**kwargs):calls.append(True);return Response()
    provider=OpenAIProvider(client_factory=Client)
    try:
        for _ in range(2):
            with pytest.raises(CloudQuotaUnavailable):await provider.chat([{'role':'user','content':'hi'}])
        assert calls==[True]
        assert status()['quota_blocked'] is True
        assert not LLMService()._should_fallback(CloudQuotaUnavailable('credit'),'openai','ollama')
    finally:reset_quota()


@pytest.mark.asyncio
async def test_vision_stays_local_even_when_cloud_text_enabled(monkeypatch,tmp_path):
    from app.runtime.service import RuntimeService
    configure_test(monkeypatch,tmp_path);configure(True)
    service=RuntimeService()
    async def installed():return {'qwen2.5vl:3b'}
    monkeypatch.setattr(service,'_installed_ollama_models',installed)
    monkeypatch.setattr(settings,'ollama_vision_model','qwen2.5vl:3b')
    assert await service._vision_provider_candidates()==[('ollama','qwen2.5vl:3b')]
    with pytest.raises(LocalModelPolicyError):
        await service._run_openai_vision('gpt-6.1-sol','image/png','fake','describe')
