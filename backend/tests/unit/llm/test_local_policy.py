import pytest
from app.config.settings import settings, apply_llm_profile, isolated_settings
from app.llm.local_policy import LocalModelPolicyError, require_model_access
from app.llm.task_router import apply_task_profile, provider_configured


@pytest.fixture(autouse=True)
def local_only(monkeypatch):
    monkeypatch.setattr(settings, 'local_models_only', True)


@pytest.mark.parametrize('endpoint', ['http://127.0.0.1:11434', 'http://localhost:11434/', 'http://[::1]:11434'])
def test_only_local_ollama_addresses_are_allowed(endpoint):
    require_model_access('ollama', endpoint)


@pytest.mark.parametrize('endpoint', ['http://example.com', 'http://127.0.0.1.example.com',
    'http://127.0.0.1@evil.test', 'http://user:pass@127.0.0.1', 'https://127.0.0.1',
    'http://127.0.0.1/proxy', 'http://127.0.0.1?q=remote', 'http://127.0.0.1#remote'])
def test_remote_or_ambiguous_model_endpoint_is_denied(endpoint):
    with pytest.raises(LocalModelPolicyError):
        require_model_access('ollama', endpoint)


@pytest.mark.parametrize('provider', ['openai', 'gemini', 'typhoon', 'compatible', 'codex', 'fish'])
def test_provider_factory_cannot_escape_local_policy(provider):
    from app.llm.factory import get_llm_provider_by_name
    with pytest.raises(LocalModelPolicyError):
        get_llm_provider_by_name(provider)
    assert not provider_configured(provider)


@pytest.mark.asyncio
@pytest.mark.parametrize('provider', ['openai', 'gemini', 'typhoon', 'compatible'])
async def test_direct_provider_instances_are_blocked_before_creating_http_client(provider, monkeypatch):
    from importlib import import_module
    module = import_module('app.llm.providers.' + provider)
    def unexpected(*args, **kwargs):
        pytest.fail('Remote model client was created')
    monkeypatch.setattr(module.httpx, 'AsyncClient', unexpected)
    instance = getattr(module, provider + '_provider')
    with pytest.raises(LocalModelPolicyError):
        await instance.chat([{'role':'user','content':'private text'}])


@pytest.mark.parametrize('intent,command,profile', [
    ('question','วันนี้เป็นไง','fast'), ('coding_task','แก้โค้ดนี้','smart'),
    ('voice_command','วางแผนงานให้หน่อย','smart'), ('desktop_app','เปิด Chrome','fast'),
])
def test_tasks_use_local_roles_even_when_cloud_providers_are_configured(intent, command, profile, monkeypatch):
    monkeypatch.setattr(settings, 'coding_provider', 'gemini')
    monkeypatch.setattr(settings, 'primary_provider', 'openai')
    with isolated_settings():
        assert apply_task_profile(intent,command) == profile
        assert settings.llm_provider == 'ollama'
        assert settings.ollama_model == (settings.ollama_fast_model if profile=='fast' else settings.ollama_smart_model)
        apply_llm_profile()
        assert settings.llm_provider == 'ollama'


@pytest.mark.asyncio
async def test_vision_candidates_stay_local_even_with_cloud_keys(monkeypatch):
    from app.runtime.service import runtime_service
    async def installed(): return {'qwen2.5vl:3b'}
    monkeypatch.setattr(settings, 'gemini_api_key', 'test-only')
    monkeypatch.setattr(settings, 'ollama_vision_model', 'qwen2.5vl:3b')
    monkeypatch.setattr(runtime_service, '_installed_ollama_models', installed)
    assert await runtime_service._vision_provider_candidates() == [('ollama','qwen2.5vl:3b')]


@pytest.mark.asyncio
async def test_codex_cli_is_never_started_under_local_policy(monkeypatch):
    from app.project_agent import codex_qwen
    def unexpected(): pytest.fail('Cloud CLI was resolved')
    monkeypatch.setattr(codex_qwen, 'codex_executable', unexpected)
    with pytest.raises(LocalModelPolicyError):
        await codex_qwen.CodexQwenPlanner(share_approved=True).plan('private source')


@pytest.mark.asyncio
async def test_cloud_speech_cannot_run_when_local_assets_are_missing(monkeypatch):
    from app.voice.asr import ASRService
    from app.voice.local_asr_pair import local_asr_pair
    from app.voice.mlx_asr import mlx_asr
    service=ASRService()
    monkeypatch.setattr(service,'_whisper_available',lambda:False)
    monkeypatch.setattr(settings,'voice_local_only',False)
    monkeypatch.setattr(local_asr_pair,'available',lambda _:False)
    monkeypatch.setattr(mlx_asr,'available',lambda _:False)
    monkeypatch.setattr(service,'_is_quiet_pcm',lambda _:False)
    def unexpected(): pytest.fail('A remote speech client was created')
    monkeypatch.setattr(service,'_client',unexpected)
    with pytest.raises(RuntimeError,match='remote voice fallback is disabled'):
        await service._transcribe(b'private audio','audio/wav')


@pytest.mark.asyncio
async def test_external_decision_model_uses_deterministic_rules_locally(monkeypatch):
    from app.decision.jev import JevDecisionService
    monkeypatch.setattr(settings,'jev_api_key','test-only')
    class NoClient:
        async def post(self,*args,**kwargs):pytest.fail('External decision model was called')
    result=await JevDecisionService(NoClient()).evaluate({'impact':{'risk':'high'}},{'needs_human_approval':{}})
    assert result['provider']=='deterministic'
    assert result['decisions']['needs_human_approval'] is True
