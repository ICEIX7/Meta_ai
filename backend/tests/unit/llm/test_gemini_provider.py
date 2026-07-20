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
