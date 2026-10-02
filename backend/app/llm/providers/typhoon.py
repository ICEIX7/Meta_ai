import httpx

from app.config.settings import settings
from app.llm.providers.base import LLMProvider


class TyphoonProvider(LLMProvider):

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        client_factory=None,
    ):
        self.api_key = api_key if api_key is not None else settings.typhoon_api_key
        self.model = model
        self.base_url = base_url
        self.client_factory = client_factory or httpx.AsyncClient

    async def chat(
        self,
        messages: list[dict],
        format: str | None = None,
    ) -> str:
        if not self.api_key:
            raise RuntimeError("Missing Typhoon API key.")

        payload = {
            "model": self.model or settings.typhoon_model,
            "messages": messages,
        }
        if settings.llm_profile == "fast":
            # Keep fast routing responsive without truncating structured Thai answers.
            payload.update({"max_tokens": 1400, "temperature": 0.2})

        if format is not None:
            payload["response_format"] = {
                "type": "json_object" if format == "json" else format,
            }

        async with self.client_factory(timeout=settings.llm_timeout_seconds) as client:
            response = await client.post(
                f"{(self.base_url or settings.typhoon_base_url).rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )

            response.raise_for_status()
            data = response.json()

            return data["choices"][0]["message"]["content"]


typhoon_provider = TyphoonProvider()
