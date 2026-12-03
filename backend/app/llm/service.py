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
            if self._should_rescue_slow_local(exc, selected_provider):
                return await self._rescue_slow_local(messages, format, exc)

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

    @staticmethod
    def _should_rescue_slow_local(exc: Exception, selected_provider: str) -> bool:
        """Use only the already-authorized Groq Free profile when local text stalls.

        This retries response generation, never tools or external actions.
        """
        return bool(
            isinstance(exc, httpx.TimeoutException)
            and selected_provider == "ollama"
            and not has_llm_provider_override()
            and settings.desktop_cloud_text_only
            and settings.desktop_cloud_provider == "compatible"
            and settings.compatible_provider_name == "Groq Free"
            and settings.compatible_api_key
            and settings.compatible_base_url.rstrip("/") == "https://api.groq.com/openai/v1"
        )

    @staticmethod
    async def _rescue_slow_local(messages: list[dict], format: str | None, local_exc: Exception) -> str:
        from app.llm.cloud_text import CloudQuotaUnavailable
        from app.streaming.progress import report_progress

        settings.llm_provider = "compatible"
        settings.llm_profile = "smart"
        settings.compatible_model = settings.compatible_smart_model
        await report_progress(
            "model-fallback",
            "โมเดลในเครื่องตอบไม่ทัน กำลังสลับไป Groq Free",
            "ยกเลิกการสร้างคำตอบเดิมแล้ว ไม่ทำเครื่องมือหรือคำสั่งซ้ำ",
        )
        try:
            rescue_messages = LLMService._compact_cloud_rescue_messages(messages)
            return await get_llm_provider_by_name("compatible").chat(messages=rescue_messages, format=format)
        except CloudQuotaUnavailable as cloud_exc:
            # The free quota can disappear between routing and generation. Use
            # a small installed model instead of retrying or selecting paid API.
            settings.llm_provider = "ollama"
            settings.llm_profile = "custom"
            settings.ollama_model = settings.ollama_emergency_model
            await report_progress(
                "model-fallback",
                "Groq Free ถึงขีดจำกัด กำลังใช้โมเดลเบาในเครื่อง",
                "ตอบจากบริบทเดิมเท่านั้น ไม่ทำเครื่องมือหรือคำสั่งซ้ำ",
            )
            try:
                emergency_messages = LLMService._compact_cloud_rescue_messages(messages, budget=6000)
                return await get_llm_provider_by_name("ollama").chat(
                    messages=emergency_messages,
                    format=format,
                )
            except Exception as emergency_exc:
                raise RuntimeError(
                    f"Local model timed out ({local_exc}); Groq Free quota was unavailable "
                    f"({cloud_exc}); emergency local model also failed ({emergency_exc})."
                ) from emergency_exc
        except Exception as cloud_exc:
            raise RuntimeError(
                f"Local model timed out ({local_exc}); Groq Free rescue also failed ({cloud_exc})."
            ) from cloud_exc

    @staticmethod
    def _compact_cloud_rescue_messages(messages: list[dict], budget: int = 12000) -> list[dict]:
        """Keep policy and the current request while dropping stale dialogue.

        Groq Free has request-size limits that can be lower than the local
        context window.  Rescue is deliberately extractive: it never generates
        a summary or treats old assistant text as a new instruction.
        """
        rows = [
            {"role": str(item.get("role") or "user"), "content": str(item.get("content") or "")}
            for item in messages
            if isinstance(item, dict) and isinstance(item.get("content"), str) and item.get("content", "").strip()
        ]
        if sum(len(item["content"]) for item in rows) <= budget:
            return rows

        selected: dict[int, dict] = {}
        remaining = budget

        system_index = next((index for index, item in enumerate(rows) if item["role"] == "system"), None)
        if system_index is not None:
            text = rows[system_index]["content"][:min(7200, remaining)]
            selected[system_index] = {**rows[system_index], "content": text}
            remaining -= len(text)

        user_index = next((index for index in range(len(rows) - 1, -1, -1) if rows[index]["role"] == "user"), None)
        if user_index is not None and remaining > 0:
            text = rows[user_index]["content"][:min(3000, remaining)]
            selected[user_index] = {**rows[user_index], "content": text}
            remaining -= len(text)

        # Prefer request-specific system guidance, then the newest dialogue.
        for index in range(len(rows) - 1, -1, -1):
            if remaining <= 0 or index in selected or rows[index]["role"] != "system":
                continue
            text = rows[index]["content"][:min(1200, remaining)]
            selected[index] = {**rows[index], "content": text}
            remaining -= len(text)
        for index in range(len(rows) - 1, -1, -1):
            if remaining <= 0 or index in selected:
                continue
            text = rows[index]["content"][:min(800, remaining)]
            selected[index] = {**rows[index], "content": text}
            remaining -= len(text)

        return [selected[index] for index in sorted(selected)]

    def _should_fallback(
        self,
        exc: Exception,
        selected_provider: str,
        fallback_provider: str,
    ) -> bool:
        from app.llm.cloud_text import CloudQuotaUnavailable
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

        if isinstance(exc, CloudQuotaUnavailable):
            return selected_provider == "compatible" and settings.compatible_provider_name == "Groq Free"
        return isinstance(exc, (httpx.HTTPError, RuntimeError))


llm_service = LLMService()
