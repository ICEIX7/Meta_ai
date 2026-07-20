import pytest

from app.llm.providers.openai import OpenAIProvider


class FakeResponse:

    def __init__(
        self,
        payload,
    ):
        self.payload = payload

    def raise_for_status(
        self,
    ):
        return None

    def json(
        self,
    ):
        return {
            "choices": [
                {
                    "message": {
                        "content": "OpenAI response",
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
        return FakeResponse(json)


@pytest.mark.asyncio
async def test_openai_provider_chat():
    FakeClient.requests = []
    provider = OpenAIProvider(
        api_key="test-key",
        model="test-model",
        base_url="https://example.test/v1",
        client_factory=FakeClient,
    )

    response = await provider.chat(
        [
            {
                "role": "user",
                "content": "Hello",
            }
        ],
        format="json",
    )

    assert response == "OpenAI response"
    assert FakeClient.requests[0]["url"] == "https://example.test/v1/chat/completions"
    assert FakeClient.requests[0]["headers"]["Authorization"] == "Bearer test-key"
    assert FakeClient.requests[0]["json"]["model"] == "test-model"
    assert FakeClient.requests[0]["json"]["response_format"] == {
        "type": "json_object",
    }


@pytest.mark.asyncio
async def test_openai_provider_requires_api_key():
    provider = OpenAIProvider(
        api_key="",
        client_factory=FakeClient,
    )

    with pytest.raises(RuntimeError):
        await provider.chat([])
