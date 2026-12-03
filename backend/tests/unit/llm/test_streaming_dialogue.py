import pytest
from app.llm.providers.ollama import OllamaProvider, TruncatedLocalResponse
from app.config.settings import settings
from app.streaming.response import response_reporter


@pytest.mark.asyncio
@pytest.mark.parametrize('complete', [True,False])
async def test_stream_delivers_real_deltas_but_requires_done(monkeypatch, complete):
    import app.llm.providers.ollama as module
    import json
    events = []
    async def reporter(event, text): events.append((event,text))
    class Response:
        async def __aenter__(self): return self
        async def __aexit__(self,*args): pass
        def raise_for_status(self): pass
        async def aiter_lines(self):
            yield json.dumps({'message':{'content':'สวัสดี'}})
            assert events[-1] == ('response_delta','สวัสดี')
            yield json.dumps({'message':{'content':'ค่ะ'}})
            if complete: yield json.dumps({'done':True})
    class Client:
        def stream(self, method, url, json): return Response()
    token = response_reporter.set(reporter)
    try:
        if complete:
            assert await OllamaProvider()._stream(Client(), {}) == 'สวัสดีค่ะ'
        else:
            with pytest.raises(ValueError,match='without completion'):
                await OllamaProvider()._stream(Client(), {})
    finally:
        response_reporter.reset(token)
    assert events[0] == ('response_reset','')
    assert response_reporter.get() is None


@pytest.mark.asyncio
async def test_stream_rejects_an_answer_cut_off_by_the_token_limit():
    import json

    class Response:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        def raise_for_status(self): pass
        async def aiter_lines(self):
            yield json.dumps({'message': {'content': '1. ขจัดความยากจน'}})
            yield json.dumps({'done': True, 'done_reason': 'length'})

    class Client:
        def stream(self, method, url, json): return Response()

    with pytest.raises(TruncatedLocalResponse, match='truncated by token limit') as exc:
        await OllamaProvider()._stream(Client(), {})
    assert exc.value.content == '1. ขจัดความยากจน'


@pytest.mark.asyncio
async def test_stream_has_a_separate_first_token_deadline(monkeypatch):
    import asyncio

    class Response:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        def raise_for_status(self): pass
        async def aiter_lines(self):
            await asyncio.sleep(0.05)
            yield '{"message":{"content":"ช้า"},"done":true}'

    class Client:
        def stream(self, method, url, json): return Response()

    monkeypatch.setattr(settings, 'ollama_first_token_timeout_seconds', 0.01)
    monkeypatch.setattr(settings, 'llm_timeout_seconds', 1)
    with pytest.raises(TimeoutError):
        await OllamaProvider()._stream(Client(), {})


@pytest.mark.asyncio
async def test_loaded_model_detection_accepts_ollama_name_and_model_fields():
    class Response:
        def raise_for_status(self): pass
        def json(self):
            return {"models": [{"name": "qwen3:8b"}, {"model": "qwen2.5:3b"}]}

    class Client:
        async def get(self, _url): return Response()

    provider = OllamaProvider()
    assert await provider._model_is_loaded(Client(), "qwen3:8b") is True
    assert await provider._model_is_loaded(Client(), "qwen2.5:3b") is True
    assert await provider._model_is_loaded(Client(), "missing:1b") is False


@pytest.mark.asyncio
@pytest.mark.parametrize("loaded,expected", [(True, 8.0), (False, 18.0)])
async def test_chat_uses_adaptive_first_token_deadline(monkeypatch, loaded, expected):
    import app.llm.providers.ollama as module

    observed = []

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass

    async def reporter(_event, _text): pass
    provider = OllamaProvider()
    monkeypatch.setattr(module.httpx, "AsyncClient", lambda **_kwargs: Client())
    monkeypatch.setattr(provider, "_model_is_loaded", lambda *_args: _async_value(loaded))

    async def stream(_client, _payload, first_token_timeout=None, reset_response=True):
        observed.append(first_token_timeout)
        return "เรียบร้อยค่ะ"

    monkeypatch.setattr(provider, "_stream", stream)
    monkeypatch.setattr(settings, "llm_profile", "fast")
    monkeypatch.setattr(settings, "llm_timeout_seconds", 30.0)
    monkeypatch.setattr(settings, "ollama_first_token_timeout_seconds", 8.0)
    monkeypatch.setattr(settings, "ollama_cold_first_token_timeout_seconds", 18.0)
    token = response_reporter.set(reporter)
    try:
        result = await provider.chat([
            {"role": "system", "content": "You are NIVA, the user's local AI assistant"},
            {"role": "user", "content": "FPGA คืออะไร"},
        ])
    finally:
        response_reporter.reset(token)

    assert result == "เรียบร้อยค่ะ"
    assert observed == [expected]


@pytest.mark.asyncio
async def test_chat_continues_a_truncated_stream_without_restarting(monkeypatch):
    import app.llm.providers.ollama as module

    calls = []

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass

    async def reporter(_event, _text): pass
    provider = OllamaProvider()
    monkeypatch.setattr(module.httpx, "AsyncClient", lambda **_kwargs: Client())
    monkeypatch.setattr(provider, "_model_is_loaded", lambda *_args: _async_value(True))

    async def stream(_client, payload, first_token_timeout=None, reset_response=True):
        calls.append((payload, reset_response))
        if len(calls) == 1:
            raise TruncatedLocalResponse("1. ขจัดความยากจน ")
        return "2. ขจัดความหิวโหย จบครบค่ะ"

    monkeypatch.setattr(provider, "_stream", stream)
    monkeypatch.setattr(settings, "llm_profile", "fast")
    monkeypatch.setattr(settings, "llm_timeout_seconds", 60.0)
    token = response_reporter.set(reporter)
    try:
        result = await provider.chat([
            {"role": "system", "content": "You are NIVA, the user's local AI assistant"},
            {"role": "user", "content": "17 เป้าหมาย SDG มีอะไรบ้าง"},
        ])
    finally:
        response_reporter.reset(token)

    assert result == "1. ขจัดความยากจน 2. ขจัดความหิวโหย จบครบค่ะ"
    assert [reset for _payload, reset in calls] == [True, False]
    assert calls[1][0]["messages"][-2]["role"] == "assistant"
    assert calls[1][0]["messages"][-2]["content"] == "1. ขจัดความยากจน "
    assert calls[1][0]["options"]["num_predict"] == 1200


async def _async_value(value):
    return value
