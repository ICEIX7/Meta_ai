from abc import ABC, abstractmethod


class LLMProvider(ABC):

    @abstractmethod
    async def chat(
        self,
        messages: list[dict],
        format: str | None = None,
    ) -> str: ...
