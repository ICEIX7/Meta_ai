import httpx

from app.config.settings import settings
from app.llm.providers.base import LLMProvider


class CompatibleProvider(LLMProvider):
    def __init__(self, client_factory=None):
        self.client_factory = client_factory or httpx.AsyncClient

    async def chat(
        self,
        messages: list[dict],
        format: str | None = None,
    ) -> str:
        from app.llm.local_policy import require_model_access
        require_model_access("compatible", settings.compatible_base_url)
        if not settings.compatible_api_key:
            raise RuntimeError("Missing compatible API key.")

        restricted = settings.desktop_cloud_text_only
        if restricted:
            from app.llm.cloud_text import require_quota
            require_quota()
            allowed_models = {
                settings.compatible_smart_model,
                settings.compatible_pro_model,
            }
            if settings.compatible_provider_name != "Groq Free" or settings.compatible_model not in allowed_models:
                raise PermissionError("โหมด Groq ฟรีอนุญาตเฉพาะโมเดลที่กำหนดไว้ ไม่สลับไปโมเดลเสียเงินค่ะ")

        payload = {
            "model": settings.compatible_model,
            "messages": messages,
        }
        if restricted:
            from app.llm.service import LLMService
            payload["messages"] = LLMService._compact_cloud_rescue_messages(messages)

        if format is not None:
            payload["response_format"] = {
                "type": "json_object" if format == "json" else format,
            }

        async with self.client_factory(
            timeout=settings.llm_timeout_seconds,
            follow_redirects=False,
            trust_env=not restricted,
        ) as client:
            response = await client.post(
                f"{settings.compatible_base_url.rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.compatible_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )

            if restricted and response.status_code == 429:
                from app.llm.cloud_text import block_quota, require_quota
                block_quota()
                require_quota()
            if restricted and 300 <= response.status_code < 400:
                raise PermissionError("Groq redirect blocked; no credentials forwarded")

            response.raise_for_status()

            data = response.json()

            return data["choices"][0]["message"]["content"]


compatible_provider = CompatibleProvider()
