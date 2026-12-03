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
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.client_factory = client_factory or httpx.AsyncClient

    async def chat(
        self,
        messages: list[dict],
        format: str | None = None,
    ) -> str:
        from app.llm.local_policy import require_model_access
        require_model_access("openai", self.base_url)
        key=self.api_key if self.api_key is not None else settings.openai_api_key
        if not key:
            raise RuntimeError("Missing OpenAI API key.")
        if settings.desktop_cloud_text_only:
            from app.llm.cloud_text import require_quota
            require_quota()
        if settings.desktop_cloud_text_only and any(not isinstance(item.get('content',''),str) for item in messages):
            raise PermissionError('โหมดนี้อนุญาตเฉพาะข้อความ ไม่ส่งภาพหรือเสียงค่ะ')

        payload = {
            "model": self.model or settings.openai_model,
            "messages": messages,
        }
        if settings.desktop_cloud_text_only:
            payload.update(store=False,max_completion_tokens=2048 if settings.llm_profile=='fast' else 4096,
                           reasoning_effort='low')

        if format is not None:
            payload["response_format"] = {
                "type": "json_object" if format == "json" else format,
            }

        options={'timeout':settings.llm_timeout_seconds}
        if self.client_factory is httpx.AsyncClient:
            options.update(trust_env=False,follow_redirects=False)
        async with self.client_factory(**options) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )

            if settings.desktop_cloud_text_only and getattr(response,'status_code',None)==429:
                error=response.json().get('error',{})
                if error.get('type')=='insufficient_quota' or error.get('code') in {'insufficient_quota','credit_balance_exhausted'}:
                    from app.llm.cloud_text import block_quota, require_quota
                    block_quota();require_quota()
            response.raise_for_status()

            data = response.json()

            choice=data['choices'][0]
            content=choice['message'].get('content')
            if choice.get('finish_reason') not in {None,'stop'} or not isinstance(content,str) or not content.strip():
                raise RuntimeError('GPT ยังตอบไม่ครบหรือไม่ได้คืนข้อความ จึงยังยืนยันคำตอบไม่ได้ค่ะ')
            return content


openai_provider = OpenAIProvider()
