import httpx

from app.config.settings import settings
from app.llm.providers.base import LLMProvider


class OpenAIProvider(LLMProvider):

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str = "https://api.openai.com/v1",
        client_factory=None,
    ):
        self.api_key = api_key if api_key is not None else settings.openai_api_key
        self.model = model
        self.base_url = base_url
        self.client_factory = client_factory or httpx.AsyncClient

    async def chat(
        self,
        messages: list[dict],
        format: str | None = None,
    ) -> str:
        if not self.api_key:
            raise RuntimeError("Missing OpenAI API key.")

        payload = {
            "model": self.model or settings.openai_model,
            "messages": messages,
        }

        if format is not None:
            payload["response_format"] = {
                "type": "json_object" if format == "json" else format,
            }

        async with self.client_factory(timeout=settings.llm_timeout_seconds) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )

            response.raise_for_status()

            data = response.json()

            return data["choices"][0]["message"]["content"]


openai_provider = OpenAIProvider()
