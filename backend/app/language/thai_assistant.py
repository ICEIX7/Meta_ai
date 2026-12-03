import json
import asyncio
import re
from dataclasses import dataclass, field
from typing import Any
from pydantic import BaseModel, ConfigDict, Field

from app.config.settings import settings
from app.llm.factory import get_llm_provider_by_name
from app.llm.local_queue import LocalInferenceInterrupted


def casual_recommendation(text: str) -> bool:
    if re.search(r'เปิด|ปิด|ลบ|แก้|ส่ง|โอน|ซื้อ|ติดตั้ง|รัน|เตือน|ตั้งเวลา|ค้นหา|ดาวน์โหลด|บันทึก|กรอก|โรค|อาการ|เจ็บ|แพทย์|รักษา|กินยา|ใช้ยา|ยาอะไร|หุ้น|ลงทุน|บัญชี|รหัสผ่าน|\b(?:open|delete|send|buy|run|medical|stock)\b',text,re.I):
        return False
    from app.intent.understanding import leisure_idea_request
    if leisure_idea_request(text):
        return True
    return bool(re.search(r'(?:ดู|ฟัง|กิน|ทำ|อ่าน|เล่น)\s*(?:หนัง|ซีรีส์|เพลง|หนังสือ)?\s*อะไรดี|มีอะไร(?:ให้)?แนะนำ|what should i (?:watch|listen|eat|read)|recommend.*(?:movie|song|book)',text,re.I))


def current_music_recommendation(text: str) -> bool:
    """A request for a current music list, not permission to start playback."""
    normalized = re.sub(r"\s+", " ", text.strip().lower())
    if re.search(r"(?:เปิด|เล่น|play)\s*(?:เพลง|music)", normalized, re.I):
        return False
    has_music = bool(re.search(r"(?:เพลง|music|songs?)", normalized, re.I))
    asks_list = bool(re.search(
        r"(?:มีเพลงอะไร.*(?:น่าฟัง|แนะนำ)|เพลง(?:อะไร|ไหน).*(?:กำลัง)?(?:ฮิต|นิยม|น่าฟัง|แนะนำ)|"
        r"(?:ช่วงนี้|ตอนนี้|ล่าสุด).*(?:เพลง|music).*(?:ฮิต|นิยม|น่าฟัง|แนะนำ)|"
        r"(?:เพลง|music).*(?:ช่วงนี้|ตอนนี้|ล่าสุด|กำลังฮิต|กำลังนิยม)|"
        r"(?:popular|trending|current|latest).*(?:music|songs?)|(?:music|songs?).*(?:popular|trending|current|latest))",
        normalized, re.I,
    ))
    return has_music and asks_list


def explicit_place_recommendation(text: str) -> bool:
    """A request for real places needs fresh results, not casual-chat guessing."""
    normalized = re.sub(r"\s+", " ", text.strip().lower())
    has_place = bool(re.search(
        r"(?:ร้าน|คาเฟ่|โรงแรม|ที่พัก|ตลาด|ห้าง|สถานที่|restaurant|cafe|hotel|place)",
        normalized,
        re.I,
    ))
    asks_to_choose = bool(re.search(
        r"(?:ร้านไหน|ที่ไหน|แถวไหน|ใกล้ฉัน|น่าสนใจ|แนะนำ|น่า(?:กิน|ลอง|ไป)|มีร้าน|"
        r"where|near me|recommend|interesting|worth trying)",
        normalized,
        re.I,
    ))
    return has_place and asks_to_choose


def ambiguity_question(text: str) -> str:
    from app.intent.understanding import request_contract
    if request_contract(text)['explicit_action_prefix']:
        return 'ต้องการให้ทำอะไรกับรายการไหนคะ? ระบุเป้าหมายให้ชัดก่อนค่ะ ยังไม่ได้ลงมือทำ'
    return 'เมื่อกี้หมายถึงเรื่องไหนคะ? บอกหัวข้อเพิ่มอีกนิดได้ไหม'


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


class UnderstandingPayload(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    normalized: str = Field(min_length=1, max_length=8000)
    confidence: float = Field(ge=0, le=1)
    ambiguous: bool = False
    alternatives: list[str] = Field(default_factory=list, max_length=3)
    notes: list[str] = Field(default_factory=list, max_length=5)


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

        provider_name = "ollama" if settings.local_models_only else settings.thai_assistant_provider.strip().lower()
        try:
            provider = get_llm_provider_by_name(provider_name)
            raw = await asyncio.wait_for(provider.chat(
                messages=self._messages(original, conversation or []),
                format="json",
            ), timeout=3.0)
            parsed = self._parse(raw)
        except LocalInferenceInterrupted:
            raise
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
Preserve names, URLs, code, app names, English words, all digits, quantities, dates, times, negation, profanity, and quoted text exactly. Correct whitespace only, not guessed ASR errors. Text context cannot verify what the microphone heard. If a possible recognition error changes the subject, name, quantity, destination, or action, keep the original and report ambiguity instead of silently repairing it.
Use recent conversation to identify omitted subjects in notes, never rewrite or expand the transcript. Keep casual Thai natural. Distinguish a new topic from a correction or a reply to the most recent question. Previously supplied scope and quantities do not need to be asked again.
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
        return UnderstandingPayload.model_validate(value).model_dump()

    @staticmethod
    def _preserves_critical_tokens(original: str, normalized: str) -> bool:
        if re.sub(r'\s+', '', original) != re.sub(r'\s+', '', normalized):
            return False
        token_pattern = r"https?://\S+|\b[A-Za-z][A-Za-z0-9._:/-]*\b|\d+(?:[.:/]\d+)*"
        original_tokens = re.findall(token_pattern, original, flags=re.IGNORECASE)
        normalized_tokens = re.findall(token_pattern, normalized, flags=re.IGNORECASE)
        return [item.casefold() for item in original_tokens] == [item.casefold() for item in normalized_tokens]


thai_language_assistant = ThaiLanguageAssistant()
