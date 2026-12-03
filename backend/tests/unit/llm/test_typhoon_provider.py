import pytest

from app.llm.providers.typhoon import TyphoonProvider


class FakeResponse:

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
                        "content": "Typhoon response",
                    }
                }
            ]
        }


class FakeClient:

    requests = []

    def __init__(
        self,
        timeout,
        **kwargs,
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
async def test_typhoon_provider_chat():
    FakeClient.requests = []
    provider = TyphoonProvider(
        api_key="test-key",
        model="test-model",
        base_url="https://typhoon.test/v1",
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

    assert response == "Typhoon response"
    assert FakeClient.requests[0]["url"] == "https://typhoon.test/v1/chat/completions"
    assert FakeClient.requests[0]["headers"]["Authorization"] == "Bearer test-key"
    assert FakeClient.requests[0]["json"]["model"] == "test-model"
    assert FakeClient.requests[0]["json"]["max_tokens"] == 1400
    assert FakeClient.requests[0]["json"]["response_format"] == {
        "type": "json_object",
    }


@pytest.mark.asyncio
async def test_typhoon_provider_requires_api_key():
    provider = TyphoonProvider(
        api_key="",
        client_factory=FakeClient,
    )

    with pytest.raises(RuntimeError):
        await provider.chat([])
