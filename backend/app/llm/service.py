import httpx

from app.config.settings import settings
from app.llm.factory import get_llm_provider
from app.llm.factory import get_llm_provider_by_name
from app.llm.factory import has_llm_provider_override


class LLMService:

    async def chat(
        self,
        messages: list[dict],
        format: str | None = None,
    ) -> str:

        provider = get_llm_provider()
        selected_provider = settings.llm_provider.strip().lower()

        try:
            return await provider.chat(
                messages=messages,
                format=format,
            )
        except Exception as exc:
            fallback_name = settings.offline_fallback_provider.strip().lower()
            if not self._should_fallback(exc, selected_provider, fallback_name):
                raise

            fallback = get_llm_provider_by_name(fallback_name)
            try:
                response = await fallback.chat(
                    messages=messages,
                    format=format,
                )
            except Exception as fallback_exc:
                raise RuntimeError(
                    f"Cloud model failed ({exc}). Offline Ollama fallback also failed "
                    f"({fallback_exc}). Start Ollama and make sure the local model is installed."
                ) from fallback_exc

            # Stay local after a cloud failure instead of retrying a broken
            # provider for every message. The user can select cloud again later.
            settings.llm_provider = fallback_name
            settings.llm_profile = "custom"
            return response

    def _should_fallback(
        self,
        exc: Exception,
        selected_provider: str,
        fallback_provider: str,
    ) -> bool:
        if not settings.offline_fallback_enabled:
            return False
        if has_llm_provider_override():
            return False
        if selected_provider == fallback_provider:
            return False
        if fallback_provider != "ollama":
            return False

        message = str(exc).lower()
        if any(marker in message for marker in ("blocked the response", "safety", "content policy")):
            return False

        return isinstance(exc, (httpx.HTTPError, RuntimeError))


llm_service = LLMService()
