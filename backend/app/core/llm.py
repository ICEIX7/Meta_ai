from app.llm.service import llm_service


class LLM:

    async def generate(
        self,
        messages,
    ):

        return await llm_service.chat(
            self._normalize_messages(messages),
        )

    async def chat(
        self,
        messages,
    ):

        return await self.generate(messages)

    async def plan(
        self,
        messages,
    ):

        return await self.generate(messages)

    async def summarize(
        self,
        messages,
    ):

        return await self.generate(messages)

    async def extract_memory(
        self,
        messages,
    ):

        return await self.generate(messages)

    def _normalize_messages(
        self,
        messages,
    ):

        if isinstance(messages, str):
            return [
                {
                    "role": "user",
                    "content": messages,
                }
            ]

        return messages


llm = LLM()
