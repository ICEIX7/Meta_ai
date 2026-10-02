import httpx
from app.config.settings import settings
from app.llm.providers.base import LLMProvider


class OllamaProvider(LLMProvider):

    def __init__(self):
        self.base_url = settings.ollama_base_url

    async def chat(
        self,
        messages: list[dict],
        format: str | None = None,
    ) -> str:

        async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds) as client:

            payload = {
                "model": settings.ollama_model,
                "messages": messages,
                "stream": False,
            }
            if settings.llm_profile == "fast":
                payload["options"] = {"num_predict": 320, "temperature": 0.2}
                if "qwen3" in settings.ollama_model.lower():
                    payload["think"] = False

            if format is not None:
                payload["format"] = format

            response = await client.post(
                f"{self.base_url}/api/chat",
                json=payload,
            )

            response.raise_for_status()

            data = response.json()

            return data["message"]["content"]


ollama_provider = OllamaProvider()
