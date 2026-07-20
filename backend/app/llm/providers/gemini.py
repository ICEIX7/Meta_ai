import httpx

from app.config.settings import settings
from app.llm.providers.base import LLMProvider


class GeminiProvider(LLMProvider):

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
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
        api_key = self.api_key if self.api_key is not None else settings.gemini_api_key
        model = self.model or settings.gemini_model

        if not api_key:
            raise RuntimeError("Missing Gemini API key. Add GEMINI_API_KEY in backend/.env and restart the backend.")

        if not model:
            raise RuntimeError("Missing Gemini model. Add GEMINI_MODEL in backend/.env or select a Gemini model in NIVA settings.")

        payload = {
            "contents": [
                self._message_to_content(message)
                for message in messages
                if message.get("role") != "system"
            ],
        }

        system_instruction = self._system_instruction(messages)

        if system_instruction:
            payload["systemInstruction"] = {
                "parts": [
                    {
                        "text": system_instruction,
                    }
                ]
            }

        if format == "json":
            payload["generationConfig"] = {
                "responseMimeType": "application/json",
            }

        async with self.client_factory(timeout=settings.llm_timeout_seconds) as client:
            response = await client.post(
                f"{self.base_url.rstrip('/')}/models/{model}:generateContent",
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": api_key,
                },
                json=payload,
            )

            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                raise RuntimeError(self._friendly_http_error(exc, model)) from exc

            data = response.json()

            return self._extract_text(data)

    def _friendly_http_error(
        self,
        exc: httpx.HTTPStatusError,
        model: str,
    ) -> str:
        status_code = exc.response.status_code

        if status_code == 400:
            return f"Gemini rejected the request for `{model}`. Check that the model name is valid and supports generateContent."

        if status_code in {401, 403}:
            return "Gemini API key was rejected. Check GEMINI_API_KEY in backend/.env."

        if status_code == 404:
            return f"Gemini model `{model}` was not found. Try `gemini-2.5-flash` first."

        if status_code == 429:
            return f"Gemini quota/rate limit hit for `{model}`. Switch to `gemini-2.5-flash` or wait before retrying."

        return f"Gemini returned HTTP {status_code} for `{model}`."

    def _extract_text(
        self,
        data: dict,
    ) -> str:
        candidates = data.get("candidates") or []
        if not candidates:
            prompt_feedback = data.get("promptFeedback") or {}
            block_reason = prompt_feedback.get("blockReason")
            if block_reason:
                raise RuntimeError(f"Gemini blocked the response: {block_reason}")
            raise RuntimeError("Gemini returned no candidates.")

        parts = ((candidates[0].get("content") or {}).get("parts") or [])
        texts = [
            str(part.get("text", ""))
            for part in parts
            if isinstance(part, dict) and part.get("text")
        ]

        if not texts:
            finish_reason = candidates[0].get("finishReason")
            raise RuntimeError(f"Gemini returned no text. Finish reason: {finish_reason or 'unknown'}")

        return "\n".join(texts)

    def _message_to_content(
        self,
        message: dict,
    ) -> dict:

        role = "model" if message.get("role") == "assistant" else "user"

        return {
            "role": role,
            "parts": [
                {
                    "text": str(message.get("content", "")),
                }
            ],
        }

    def _system_instruction(
        self,
        messages: list[dict],
    ) -> str:

        return "\n".join(
            str(message.get("content", ""))
            for message in messages
            if message.get("role") == "system"
        )


gemini_provider = GeminiProvider()
