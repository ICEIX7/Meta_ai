import httpx

from app.config.settings import settings
from app.llm.providers.base import LLMProvider


class CompatibleProvider(LLMProvider):
    async def chat(
        self,
        messages: list[dict],
        format: str | None = None,
    ) -> str:
        if not settings.compatible_api_key:
            raise RuntimeError("Missing compatible API key.")

        payload = {
            "model": settings.compatible_model,
            "messages": messages,
        }

        if format is not None:
            payload["response_format"] = {
                "type": "json_object" if format == "json" else format,
            }

        async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds) as client:
            response = await client.post(
                f"{settings.compatible_base_url.rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.compatible_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )

            response.raise_for_status()

            data = response.json()

            return data["choices"][0]["message"]["content"]


compatible_provider = CompatibleProvider()
