import json
import re
from dataclasses import dataclass, field
from typing import Any

from app.config.settings import settings
from app.llm.factory import get_llm_provider_by_name


@dataclass(frozen=True)
class ThaiUnderstanding:
    original: str
    normalized: str
    confidence: float
    ambiguous: bool = False
    alternatives: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    provider: str = "disabled"

    @property
    def can_replace(self) -> bool:
        return (
            not self.ambiguous
            and self.confidence >= settings.thai_assistant_min_confidence
            and bool(self.normalized.strip())
        )


class ThaiLanguageAssistant:
    """A non-executing Thai semantic preprocessor for fallback-routed commands."""

    _thai = re.compile(r"[\u0E00-\u0E7F]")
    _code_fence = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)

    async def understand(
        self,
        text: str,
        conversation: list[dict[str, Any]] | None = None,
    ) -> ThaiUnderstanding:
        original = " ".join(text.strip().split())
        if not settings.thai_assistant_enabled or not self._thai.search(original):
            return ThaiUnderstanding(original, original, 1.0, provider="disabled")

        provider_name = settings.thai_assistant_provider.strip().lower()
        try:
            provider = get_llm_provider_by_name(provider_name)
            raw = await provider.chat(
                messages=self._messages(original, conversation or []),
                format="json",
            )
            parsed = self._parse(raw)
        except Exception as exc:
            return ThaiUnderstanding(
                original, original, 0.0, ambiguous=True,
                notes=[f"thai_assistant_unavailable:{type(exc).__name__}"],
                provider=provider_name,
            )

        normalized = " ".join(str(parsed.get("normalized") or original).strip().split())
        if not self._preserves_critical_tokens(original, normalized):
            return ThaiUnderstanding(
                original, original, 0.0, ambiguous=True,
                notes=["critical_tokens_changed"], provider=provider_name,
            )
        return ThaiUnderstanding(
            original=original,
            normalized=normalized,
            confidence=max(0.0, min(1.0, float(parsed.get("confidence", 0.0)))),
            ambiguous=bool(parsed.get("ambiguous", False)),
            alternatives=[str(item)[:200] for item in parsed.get("alternatives", [])[:3]],
            notes=[str(item)[:200] for item in parsed.get("notes", [])[:5]],
            provider=provider_name,
        )

    @staticmethod
    def _messages(text: str, conversation: list[dict[str, Any]]) -> list[dict[str, str]]:
        recent = []
        for item in conversation[-4:]:
            if not isinstance(item, dict) or item.get("role") not in {"user", "assistant"}:
                continue
            content = re.sub(r"[\r\n]+", " ", str(item.get("content") or "")).strip()[:500]
            if content:
                recent.append(f"{item['role']}: {content}")
        context = "\n".join(recent) or "(none)"
        system = """
You are NIVA's Thai Understanding Assistant. You interpret Thai and Thai-English input before routing.
Return JSON only with: normalized (string), confidence (0..1), ambiguous (boolean), alternatives (array), notes (array).
Do not answer the user. Do not create a plan, call tools, add facts, change intent, or make the request more polite.
Preserve names, URLs, code, app names, English words, all digits, quantities, dates, times, negation, profanity, and quoted text exactly unless correcting an obvious spacing or ASR error supported by context.
Expand omitted Thai subjects only when recent conversation makes them unambiguous. Keep casual Thai natural.
If two meanings are plausible, keep the original text, set ambiguous=true, and provide at most three short alternatives.
""".strip()
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": f"Recent conversation:\n{context}\n\nInput:\n{text}"},
        ]

    @classmethod
    def _parse(cls, raw: str) -> dict[str, Any]:
        cleaned = cls._code_fence.sub("", raw.strip())
        value = json.loads(cleaned)
        if not isinstance(value, dict):
            raise ValueError("Thai assistant response must be a JSON object")
        return value

    @staticmethod
    def _preserves_critical_tokens(original: str, normalized: str) -> bool:
        token_pattern = r"https?://\S+|\b[A-Za-z][A-Za-z0-9._:/-]*\b|\d+(?:[.:/]\d+)*"
        original_tokens = re.findall(token_pattern, original, flags=re.IGNORECASE)
        normalized_tokens = re.findall(token_pattern, normalized, flags=re.IGNORECASE)
        return [item.casefold() for item in original_tokens] == [item.casefold() for item in normalized_tokens]


thai_language_assistant = ThaiLanguageAssistant()
