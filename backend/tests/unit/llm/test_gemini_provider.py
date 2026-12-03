import pytest

from app.config.settings import settings
from app.llm.providers.gemini import GeminiProvider


class FakeResponse:

    def raise_for_status(
        self,
    ):
        return None

    def json(
        self,
    ):
        return {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": "Gemini response",
                            }
                        ]
                    }
                }
            ]
        }


class FakeClient:

    requests = []

    def __init__(
        self,
        timeout,
    ):
        self.timeout = timeout

    async def __aenter__(
        self,
    ):
        return self

    async def __aexit__(
        self,
        exc_type,
        exc,
        tb,
    ):
        return None

    async def post(
        self,
        url,
        headers,
        json,
    ):
        self.requests.append(
            {
                "url": url,
                "headers": headers,
                "json": json,
            }
        )
        return FakeResponse()


@pytest.mark.asyncio
async def test_gemini_provider_chat():
    FakeClient.requests = []
    provider = GeminiProvider(
        api_key="test-key",
        model="test-model",
        base_url="https://gemini.test/v1",
        client_factory=FakeClient,
    )

    response = await provider.chat(
        [
            {
                "role": "system",
                "content": "Be concise",
            },
            {
                "role": "user",
                "content": "Hello",
            },
        ],
        format="json",
    )

    assert response == "Gemini response"
    assert FakeClient.requests[0]["url"] == "https://gemini.test/v1/models/test-model:generateContent"
    assert FakeClient.requests[0]["headers"]["x-goog-api-key"] == "test-key"
    assert FakeClient.requests[0]["json"]["systemInstruction"]["parts"][0]["text"] == "Be concise"
    assert FakeClient.requests[0]["json"]["generationConfig"] == {
        "responseMimeType": "application/json",
    }


@pytest.mark.asyncio
async def test_gemini_provider_requires_api_key():
    provider = GeminiProvider(
        api_key="",
        client_factory=FakeClient,
    )

    with pytest.raises(RuntimeError):
        await provider.chat([])


@pytest.mark.asyncio
async def test_gemini_provider_reads_runtime_settings(monkeypatch):
    FakeClient.requests = []
    monkeypatch.setattr(settings, "gemini_api_key", "runtime-key")
    monkeypatch.setattr(settings, "gemini_model", "runtime-model")

    provider = GeminiProvider(
        client_factory=FakeClient,
        base_url="https://gemini.test/v1/",
    )

    response = await provider.chat(
        [
            {
                "role": "user",
                "content": "Hello",
            },
        ],
    )

    assert response == "Gemini response"
    assert FakeClient.requests[0]["url"] == "https://gemini.test/v1/models/runtime-model:generateContent"
    assert FakeClient.requests[0]["headers"]["x-goog-api-key"] == "runtime-key"


def test_thought_parts_are_not_spoken():
    assert GeminiProvider()._extract_text({'candidates':[{'content':{'parts':[
        {'thought':True,'text':'internal reasoning'}, {'text':'Final reply'}]}}]}) == 'Final reply'


@pytest.mark.asyncio
async def test_restricted_flash_requires_confirmation_and_refuses_other_models(monkeypatch):
    monkeypatch.setattr(settings,'desktop_cloud_text_only',True)
    monkeypatch.setattr(settings,'desktop_cloud_provider','gemini')
    monkeypatch.setattr(settings,'local_models_only',False)
    monkeypatch.setattr(settings,'gemini_free_tier_confirmed',False)
    provider=GeminiProvider(api_key='test-key',model='gemini-3.6-flash',client_factory=FakeClient)
    with pytest.raises(PermissionError):
        await provider.chat([])
    monkeypatch.setattr(settings,'gemini_free_tier_confirmed',True)
    provider.model='gemini-pro'
    with pytest.raises(PermissionError):
        await provider.chat([])
    provider.model='gemini-3.6-flash'
    provider.base_url='https://evil.test/v1beta'
    with pytest.raises(PermissionError):
        await provider.chat([])


@pytest.mark.asyncio
async def test_free_gemini_429_stops_once_without_credential_leak_or_fallback(monkeypatch):
    from app.llm.cloud_text import CloudQuotaUnavailable,reset_quota
    monkeypatch.setattr(settings,'desktop_cloud_text_only',True)
    monkeypatch.setattr(settings,'desktop_cloud_provider','gemini')
    monkeypatch.setattr(settings,'local_models_only',False)
    monkeypatch.setattr(settings,'gemini_free_tier_confirmed',True)
    calls=[]
    class Client:
        def __init__(self,**options):
            assert options['follow_redirects'] is False
            assert options['trust_env'] is False
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def post(self,url,**options):
            calls.append(url)
            assert options['json']['generationConfig']['thinkingConfig']['thinkingLevel']=='low'
            return type('Response',(),{'status_code':429})()
    try:
        provider=GeminiProvider(api_key='secret-test-key',model='gemini-3.6-flash',client_factory=Client)
        for _ in range(2):
            with pytest.raises(CloudQuotaUnavailable,match='โควตาฟรี'):
                await provider.chat([{'role':'user','content':'test'}])
        assert len(calls)==1
        assert 'secret' not in calls[0]
    finally:
        reset_quota()
