import pytest
from app.config.settings import Settings, settings
from app.llm.task_router import apply_task_profile, provider_model
from app.llm.providers.ollama import OllamaProvider


def test_default_primary_is_qwen_not_legacy_three_billion():
    defaults=Settings(_env_file=None)
    assert defaults.ollama_fast_model == defaults.ollama_smart_model == 'qwen3:8b'
    assert defaults.ollama_context_tokens == 4096
    assert defaults.ollama_keep_alive_seconds == 60


@pytest.mark.parametrize('intent,command', [('voice_command','ช่วยคิดหน่อย'),('question','เล่าให้ฟัง'),('coding_task','ตรวจโค้ด')])
def test_primary_routes_and_trace_match_without_cloud(monkeypatch,intent,command):
    monkeypatch.setattr(settings,'llm_profile','fast')
    monkeypatch.setattr(settings,'llm_provider','ollama')
    monkeypatch.setattr(settings,'ollama_model','qwen3:8b')
    monkeypatch.setattr(settings,'local_models_only',True)
    monkeypatch.setattr(settings,'ollama_fast_model','qwen3:8b')
    monkeypatch.setattr(settings,'ollama_smart_model','qwen3:8b')
    profile=apply_task_profile(intent,command)
    assert settings.llm_provider=='ollama'
    assert settings.ollama_model==provider_model('ollama',profile)=='qwen3:8b'


@pytest.mark.asyncio
async def test_smart_profile_disables_hidden_thinking_and_bounds_memory(monkeypatch):
    import app.llm.providers.ollama as module
    requests=[]
    class Response:
        def raise_for_status(self):pass
        def json(self):return {'message':{'content':'ตอบแล้ว'}}
    class Client:
        def __init__(self,**kwargs):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def post(self,url,json):requests.append(json);return Response()
    monkeypatch.setattr(module.httpx,'AsyncClient',Client)
    monkeypatch.setattr(settings,'llm_profile','smart')
    monkeypatch.setattr(settings,'ollama_model','qwen3:8b')
    monkeypatch.setattr(settings,'ollama_context_tokens',8192)
    await OllamaProvider().chat([{'role':'user','content':'ช่วยวิเคราะห์'}])
    assert requests[0]['think'] is False
    assert requests[0]['options']['num_ctx']==8192
    assert requests[0]['options']['num_predict']==1024
    assert requests[0]['keep_alive']==60
