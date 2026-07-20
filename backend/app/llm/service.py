from app.llm.factory import get_llm_provider


class LLMService:

    async def chat(
        self,
        messages: list[dict],
        format: str | None = None,
    ) -> str:

        provider = get_llm_provider()

        return await provider.chat(
            messages=messages,
            format=format,
        )


llm_service = LLMService()
