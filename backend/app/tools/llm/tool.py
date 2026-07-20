from app.llm.service import LLMService, llm_service
from app.tools.base import Tool


class LLMTool(Tool):

    name = "llm"

    capability = "llm"

    description = "Run LLM-powered text operations"

    schema = {
        "required": [
            "action",
        ],
    }

    def __init__(
        self,
        service: LLMService | None = None,
    ):
        self.service = service or llm_service

    async def execute(
        self,
        arguments: dict,
    ):

        action = arguments.get("action")

        if action == "chat":
            return await self._chat(arguments)

        if action == "summary":
            return await self._summary(arguments)

        if action == "extract":
            return await self._extract(arguments)

        if action == "classify":
            return await self._classify(arguments)

        if action == "transform":
            return await self._transform(arguments)

        raise ValueError(f"Unknown llm action: {action}")

    async def _chat(
        self,
        arguments: dict,
    ) -> str:

        messages = arguments.get("messages")

        if messages is None:
            prompt = arguments.get("prompt")

            if not prompt:
                raise ValueError("Missing required argument: prompt")

            messages = [
                {
                    "role": "user",
                    "content": prompt,
                }
            ]

        return await self.service.chat(messages)

    async def _summary(
        self,
        arguments: dict,
    ) -> str:

        text = self._text(arguments)

        return await self.service.chat(
            [
                {
                    "role": "system",
                    "content": "Summarize the user's content clearly and briefly.",
                },
                {
                    "role": "user",
                    "content": text,
                },
            ]
        )

    async def _extract(
        self,
        arguments: dict,
    ) -> str:

        text = self._text(arguments)

        instruction = arguments.get(
            "instruction",
            "Extract the important facts from the user's content.",
        )

        return await self.service.chat(
            [
                {
                    "role": "system",
                    "content": instruction,
                },
                {
                    "role": "user",
                    "content": text,
                },
            ]
        )

    async def _classify(
        self,
        arguments: dict,
    ) -> str:

        text = self._text(arguments)

        labels = arguments.get("labels", [])

        return await self.service.chat(
            [
                {
                    "role": "system",
                    "content": f"Classify the user's content. Labels: {labels}",
                },
                {
                    "role": "user",
                    "content": text,
                },
            ]
        )

    async def _transform(
        self,
        arguments: dict,
    ) -> str:

        text = self._text(arguments)

        instruction = arguments.get("instruction")

        if not instruction:
            raise ValueError("Missing required argument: instruction")

        return await self.service.chat(
            [
                {
                    "role": "system",
                    "content": instruction,
                },
                {
                    "role": "user",
                    "content": text,
                },
            ]
        )

    def _text(
        self,
        arguments: dict,
    ) -> str:

        text = arguments.get("text")

        if text is None:
            text = arguments.get("content")

        if text is None:
            raise ValueError("Missing required argument: text")

        return str(text)
